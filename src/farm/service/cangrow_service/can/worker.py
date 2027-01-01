"""Farm-side CAN worker: decode frames, provision nodes, send commands."""

import logging
import threading
import time
from typing import Any

from shared.crop_stages import current_stage_entry, stage_bands
from shared.db import open_session
from shared.models.can_frame import CanFrameDirection
from shared.models.crop import Crop
from shared.models.crop_stage import CropStage
from shared.models.environment import Environment
from shared.schedule import active_targets

from cangrow_service.can import protocol
from cangrow_service.can.registry import NodeRegistry
from cangrow_service.can.router import TelemetryRouter
from cangrow_service.can.tap import CanFrameTap
from cangrow_service.can.transport import CanTransport

logger = logging.getLogger(__name__)

COMMAND_CODES = {
    "identify": protocol.CMD_IDENTIFY,
    "all-off": protocol.CMD_ALL_OFF,
    "factory-reset": protocol.CMD_FACTORY_RESET,
    "set-heartbeat": protocol.CMD_SET_HEARTBEAT,
    "heat-on": protocol.CMD_HEAT_ON,
    "heat-off": protocol.CMD_HEAT_OFF,
    "set-pwm": protocol.CMD_PWM_SET,
}

_RELAY_OUTPUTS = (
    ("light", protocol.CMD_LIGHT_ON, protocol.CMD_LIGHT_OFF),
    ("heat", protocol.CMD_HEAT_ON, protocol.CMD_HEAT_OFF),
    ("humidity", protocol.CMD_HUMIDITY_ON, protocol.CMD_HUMIDITY_OFF),
)
_DEFAULT_RELAY_STATE = {"light": False, "heat": False, "humidity": False}
TIME_BROADCAST_INTERVAL_SECONDS = 1.0


class CanWorker:
    """Runs the CAN frame loop and owns farm-to-node command TX."""

    def __init__(
        self,
        transport: CanTransport,
        registry: NodeRegistry,
        router: TelemetryRouter,
        tap: CanFrameTap | None = None,
        engine=None,
    ) -> None:
        self._transport = transport
        self._registry = registry
        self._router = router
        self._tap = tap
        self._engine = engine
        self._tx_lock = threading.Lock()
        self._sequence = 0
        self._manual_heat: dict[int, bool] = {}
        self._last_relay_check: dict[
            int, tuple[dict[str, bool], dict[str, bool]]
        ] = {}
        self._time_broadcast_failed = False

    def run(self, stop_event: threading.Event) -> None:
        """Poll the bus until shutdown; keep running through frame errors."""
        next_time_broadcast = 0.0
        while not stop_event.is_set():
            now = time.monotonic()
            if now >= next_time_broadcast:
                next_time_broadcast = now + TIME_BROADCAST_INTERVAL_SECONDS
                self._send_time_broadcast()
            try:
                frame = self._transport.receive(timeout=0.1)
            except Exception:
                logger.exception("Unexpected CAN receive failure")
                stop_event.wait(0.5)
                continue
            if frame is None:
                continue
            node_record_id: int | None = None
            try:
                node_record_id = self._handle_frame(*frame)
            except Exception:
                logger.exception("Failed to handle CAN frame")
                # Avoid a hot loop if one malformed frame keeps failing.
                stop_event.wait(0.05)
            self._publish_frame(
                "rx", *frame, node_record_id=node_record_id
            )

    def execute_command(
        self,
        command: str,
        node_id: int,
        arg: int = 0,
        *,
        interval_ms: int | None = None,
        duty: int | None = None,
    ) -> dict[str, Any]:
        """Send a farm command to a known node; called from the control thread."""
        if not isinstance(command, str):
            raise ValueError("command must be a string")
        code = COMMAND_CODES.get(command)
        if code is None:
            raise ValueError(
                f"unknown command {command!r}; expected one of "
                f"{', '.join(sorted(COMMAND_CODES))}"
            )
        if isinstance(node_id, bool) or not isinstance(node_id, int):
            raise ValueError("node_id must be an integer")
        if isinstance(arg, bool) or not isinstance(arg, int):
            raise ValueError("arg must be an integer")
        if not 1 <= node_id <= 0xFFFF:
            raise ValueError("node_id must be between 1 and 65535")
        if not 0 <= arg <= 0xFF:
            raise ValueError("arg must be between 0 and 255")
        if command == "set-heartbeat":
            if isinstance(interval_ms, bool) or not isinstance(interval_ms, int):
                raise ValueError("interval_ms must be an integer")
            if not (
                protocol.MIN_HEARTBEAT_INTERVAL_MS
                <= interval_ms
                <= protocol.MAX_HEARTBEAT_INTERVAL_MS
            ):
                raise ValueError(
                    "interval_ms must be between "
                    f"{protocol.MIN_HEARTBEAT_INTERVAL_MS} and "
                    f"{protocol.MAX_HEARTBEAT_INTERVAL_MS}"
                )
        if command == "set-pwm":
            if isinstance(duty, bool) or not isinstance(duty, int):
                raise ValueError("duty must be an integer")
            if not 0 <= duty <= 100:
                raise ValueError("duty must be between 0 and 100")
        node_record_id = self._registry.active_node_record_id(node_id)
        if node_record_id is None:
            raise ValueError(f"no active node with node Id {node_id}")

        with self._tx_lock:
            sequence = self._next_sequence()
            can_id = protocol.build_id(
                protocol.PRIORITY_COMMAND,
                protocol.CLASS_COMMAND,
                node_id,
                code,
            )
            if command == "set-heartbeat":
                data = protocol.encode_heartbeat_interval(interval_ms, sequence)
            elif command == "set-pwm":
                data = protocol.encode_pwm_set(arg, duty, sequence)
            else:
                data = protocol.encode_command(arg, sequence)
            sent = self._transport.send(can_id, data)
            if sent:
                self._record_desired_state(command, node_id)

        if not sent:
            raise RuntimeError("CAN send failed")
        self._publish_frame(
            "tx",
            can_id,
            data,
            f"COMMAND {command}",
            node_record_id=node_record_id,
        )
        if command == "set-heartbeat":
            detail = f"interval_ms={interval_ms}"
        elif command == "set-pwm":
            detail = f"index={arg}, duty={duty}%"
        else:
            detail = f"arg={arg}"
        logger.info(
            "Sent command %s to CAN node %d (%s, seq=%d)",
            command,
            node_id,
            detail,
            sequence,
        )
        result: dict[str, Any] = {
            "command": command,
            "node_id": node_id,
            "seq": sequence,
        }
        if command == "set-heartbeat":
            result["interval_ms"] = interval_ms
        if command == "set-pwm":
            result["duty"] = duty
        return result

    def _record_desired_state(self, command: str, node_id: int) -> None:
        if command in (
            "all-off",
            "factory-reset",
            "factory-reset-new-token",
        ):
            self._manual_heat.pop(node_id, None)
            return
        if command == "heat-on":
            self._manual_heat[node_id] = True
        elif command == "heat-off":
            self._manual_heat[node_id] = False

    def _desired_state(
        self, node_id: int, node_record_id: int
    ) -> dict[str, bool]:
        off = dict(_DEFAULT_RELAY_STATE)
        if self._engine is None:
            return off
        environment_id = self._registry.find_environment_id_for_node(
            node_record_id
        )
        if environment_id is None:
            return off
        try:
            with open_session(self._engine) as session:
                environment = session.get(Environment, environment_id)
                if (
                    environment is None
                    or not environment.is_active
                    or environment.primary_crop_id is None
                ):
                    return off
                crop = session.get(Crop, environment.primary_crop_id)
                if (
                    crop is None
                    or not crop.is_active
                    or crop.environment_id != environment_id
                ):
                    return off
                entry = current_stage_entry(session, crop.id or 0)
                if entry is None:
                    return off
                stage = session.get(CropStage, entry.stage_id)
                if stage is None or not stage.is_active:
                    return off
                bands = stage_bands(session, stage.id or 0)
                if not bands:
                    return off
                targets = active_targets(bands, stage)
        except Exception:
            logger.exception(
                "Failed to resolve schedule for environment %d", environment_id
            )
            return off
        return {
            "light": bool(targets["light_status"]),
            "heat": self._manual_heat.get(node_id, False),
            "humidity": False,
        }

    def _next_sequence(self) -> int:
        self._sequence = (self._sequence + 1) & 0xFF
        return self._sequence

    def _handle_frame(self, can_id: int, data: bytes) -> int | None:
        parsed = protocol.parse_id(can_id)
        if parsed is None:
            return None
        _priority, frame_class, node_field, subtype = parsed
        if frame_class == protocol.CLASS_DISCOVERY:
            return self._handle_discovery(subtype, node_field, data)
        if frame_class == protocol.CLASS_COMMAND:
            if subtype == protocol.CMD_REQUEST_STATE:
                return self._handle_state_request(node_field, data)
            return None
        if frame_class == protocol.CLASS_CONFIG:
            if subtype == protocol.SUBTYPE_VERSION:
                return self._handle_version(node_field, data)
            if subtype == protocol.SUBTYPE_DIAG:
                return self._handle_diag(node_field, data)
        if frame_class == protocol.CLASS_TELEMETRY:
            if subtype == protocol.SUBTYPE_TELEMETRY:
                return self._handle_telemetry(node_field, data)
            if subtype == protocol.SUBTYPE_PWM_TELEMETRY:
                return self._handle_pwm_telemetry(node_field, data)
        return None

    def _handle_discovery(
        self, subtype: int, node_field: int, data: bytes
    ) -> int | None:
        if subtype == protocol.SUBTYPE_HELLO:
            return self._handle_hello(data)
        if subtype == protocol.SUBTYPE_ASSIGN_ACK:
            decoded = protocol.decode_assign_ack(data)
            if decoded is not None:
                return self._registry.record_presence("ASSIGN_ACK", *decoded)
        elif subtype == protocol.SUBTYPE_HEARTBEAT:
            token = protocol.decode_heartbeat(data)
            if token is not None:
                return self._registry.record_presence(
                    "HEARTBEAT", token, node_field, protocol.STATUS_OK
                )
        return None

    def _handle_hello(self, data: bytes) -> int | None:
        decoded = protocol.decode_hello(data)
        if decoded is None:
            logger.warning("Ignoring malformed HELLO")
            return None
        token, node_type_code, _protocol_version = decoded
        adoption = self._registry.adopt_hello(token, node_type_code)
        if adoption is None:
            return None
        self._send_assign(token, adoption.node_id, adoption.node_record_id)
        return adoption.node_record_id

    def _handle_state_request(self, node_id: int, data: bytes) -> int | None:
        if protocol.decode_command(data) is None:
            logger.warning("Ignoring malformed STATE_REQUEST")
            return None
        node_record_id = self._registry.active_node_record_id(node_id)
        if node_record_id is None:
            logger.debug("Ignoring state request from unknown CAN node %d", node_id)
            return None
        if self._registry.node_type_for_record(node_record_id) != "environment":
            return None
        desired = self._desired_state(node_id, node_record_id)
        self._send_relay_commands(desired, node_id, node_record_id)
        return node_record_id

    def _send_relay_commands(
        self,
        desired: dict[str, bool],
        node_id: int,
        node_record_id: int,
        outputs: set[str] | None = None,
    ) -> None:
        frames: list[tuple[int, bytes, str]] = []
        with self._tx_lock:
            for output, on_code, off_code in _RELAY_OUTPUTS:
                if outputs is not None and output not in outputs:
                    continue
                on = bool(desired.get(output, False))
                code = on_code if on else off_code
                sequence = self._next_sequence()
                can_id = protocol.build_id(
                    protocol.PRIORITY_COMMAND,
                    protocol.CLASS_COMMAND,
                    node_id,
                    code,
                )
                data = protocol.encode_command(0, sequence)
                sent = self._transport.send(can_id, data)
                if not sent:
                    logger.warning(
                        "Failed to send %s state to CAN node %d",
                        output,
                        node_id,
                    )
                    continue
                label = f"{output}-{'on' if on else 'off'}"
                frames.append((can_id, data, label))
        for can_id, data, label in frames:
            self._publish_frame(
                "tx",
                can_id,
                data,
                f"COMMAND {label}",
                node_record_id=node_record_id,
            )

    def _reconcile_relays(
        self, node_id: int, node_record_id: int, flags: int
    ) -> None:
        reported = {
            "light": bool(flags & protocol.FLAG_LIGHT_ON),
            "heat": bool(flags & protocol.FLAG_HEAT_ON),
            "humidity": bool(flags & protocol.FLAG_HUMIDITY_ON),
        }
        desired = self._desired_state(node_id, node_record_id)
        current = (reported, desired)
        if self._last_relay_check.get(node_id) == current:
            return
        self._last_relay_check[node_id] = current
        mismatched = {
            output
            for output in _DEFAULT_RELAY_STATE
            if reported[output] != desired[output]
        }
        if not mismatched:
            return
        logger.info(
            "Reconciling CAN node %d relays: %s in reported state, desired %s",
            node_id,
            ", ".join(
                f"{output}={'on' if reported[output] else 'off'}"
                for output in sorted(mismatched)
            ),
            ", ".join(
                f"{output}={'on' if desired[output] else 'off'}"
                for output in sorted(mismatched)
            ),
        )
        self._send_relay_commands(
            desired, node_id, node_record_id, outputs=mismatched
        )

    def _handle_version(self, node_id: int, data: bytes) -> int | None:
        decoded = protocol.decode_version(data)
        if decoded is None:
            logger.warning("Ignoring malformed VERSION")
            return None
        build_seq, protocol_version = decoded
        return self._registry.record_version(
            node_id, build_seq, protocol_version
        )

    def _handle_diag(self, node_id: int, data: bytes) -> int | None:
        decoded = protocol.decode_diag(data)
        if decoded is None:
            logger.warning("Ignoring malformed DIAG")
            return None
        uptime_ms, min_ms, avg_ms, max_ms, flags = decoded
        return self._registry.record_health(
            node_id, uptime_ms, min_ms, avg_ms, max_ms, flags
        )

    def _send_time_broadcast(self) -> None:
        epoch_ms = int(time.time() * 1000)
        payload = protocol.encode_time(epoch_ms)
        can_id = protocol.build_id(
            protocol.PRIORITY_CONFIG,
            protocol.CLASS_CONFIG,
            0,
            protocol.SUBTYPE_TIME,
        )
        with self._tx_lock:
            sent = self._transport.send(can_id, payload)
        if not sent:
            if not self._time_broadcast_failed:
                logger.warning("Failed to send CAN TIME broadcast")
                self._time_broadcast_failed = True
            return
        if self._time_broadcast_failed:
            logger.info("CAN TIME broadcast recovered")
            self._time_broadcast_failed = False
        self._publish_frame("tx", can_id, payload, "TIME")

    def _handle_telemetry(self, node_id: int, data: bytes) -> int | None:
        node_record_id = self._router.route_telemetry(node_id, data)
        if node_record_id is None:
            return None
        if self._registry.node_type_for_record(node_record_id) != "environment":
            return node_record_id
        decoded = protocol.decode_telemetry(data)
        if decoded is not None:
            self._reconcile_relays(node_id, node_record_id, decoded[3])
        return node_record_id

    def _handle_pwm_telemetry(self, node_id: int, data: bytes) -> int | None:
        decoded = protocol.decode_pwm_telemetry(data)
        if decoded is None:
            logger.warning("Ignoring malformed PWM_TELEMETRY")
            return None
        _index, _duty, _seq = decoded
        snapshot = self._registry.record_telemetry_node(node_id)
        return snapshot.id if snapshot is not None else None

    def _send_assign(
        self, token: bytes, assigned_id: int, node_record_id: int
    ) -> None:
        can_id = protocol.build_id(
            protocol.PRIORITY_CONFIG,
            protocol.CLASS_DISCOVERY,
            protocol.token_hash(token),
            protocol.SUBTYPE_ASSIGN,
        )
        payload = protocol.encode_assign(token, protocol.STATUS_OK, assigned_id)
        with self._tx_lock:
            sent = self._transport.send(can_id, payload)
        if not sent:
            logger.warning(
                "Failed to send ASSIGN for node Id %d; node will retry HELLO",
                assigned_id,
            )
            return
        self._publish_frame(
            "tx", can_id, payload, "ASSIGN", node_record_id=node_record_id
        )

    def _publish_frame(
        self,
        direction: CanFrameDirection,
        can_id: int,
        data: bytes,
        label: str | None = None,
        node_record_id: int | None = None,
    ) -> None:
        if self._tap is None:
            return
        node_type = (
            self._registry.node_type_for_record(node_record_id)
            if node_record_id is not None
            else None
        )
        try:
            self._tap.publish(
                direction,
                can_id,
                data,
                label,
                node_record_id=node_record_id,
                node_type=node_type,
            )
        except Exception:
            logger.exception("Failed to publish CAN frame to tap")
