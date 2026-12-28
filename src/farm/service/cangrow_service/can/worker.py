"""Farm-side CAN worker: decode frames, provision nodes, send commands."""

import logging
import threading
from typing import Any

from shared.models.can_frame import CanFrameDirection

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
}


class CanWorker:
    """Runs the CAN frame loop and owns farm-to-node command TX."""

    def __init__(
        self,
        transport: CanTransport,
        registry: NodeRegistry,
        router: TelemetryRouter,
        tap: CanFrameTap | None = None,
    ) -> None:
        self._transport = transport
        self._registry = registry
        self._router = router
        self._tap = tap
        self._tx_lock = threading.Lock()
        self._sequence = 0

    def run(self, stop_event: threading.Event) -> None:
        """Poll the bus until shutdown; keep running through frame errors."""
        while not stop_event.is_set():
            try:
                frame = self._transport.receive(timeout=0.1)
            except Exception:
                logger.exception("Unexpected CAN receive failure")
                stop_event.wait(0.5)
                continue
            if frame is None:
                continue
            self._publish_frame("rx", *frame)
            try:
                self._handle_frame(*frame)
            except Exception:
                logger.exception("Failed to handle CAN frame")
                # Avoid a hot loop if one malformed frame keeps failing.
                stop_event.wait(0.05)

    def execute_command(
        self, command: str, node_id: int, arg: int = 0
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
        if not self._registry.has_active_node(node_id):
            raise ValueError(f"no active node with node Id {node_id}")

        with self._tx_lock:
            sequence = self._next_sequence()
            can_id = protocol.build_id(
                protocol.PRIORITY_COMMAND,
                protocol.CLASS_COMMAND,
                node_id,
                code,
            )
            data = protocol.encode_command(arg, sequence)
            sent = self._transport.send(can_id, data)

        if not sent:
            raise RuntimeError("CAN send failed")
        self._publish_frame("tx", can_id, data, f"COMMAND {command}")
        logger.info(
            "Sent command %s to CAN node %d (arg=%d, seq=%d)",
            command,
            node_id,
            arg,
            sequence,
        )
        return {"command": command, "node_id": node_id, "seq": sequence}

    def _next_sequence(self) -> int:
        self._sequence = (self._sequence + 1) & 0xFF
        return self._sequence

    def _handle_frame(self, can_id: int, data: bytes) -> None:
        parsed = protocol.parse_id(can_id)
        if parsed is None:
            return
        _priority, frame_class, node_field, subtype = parsed
        if frame_class == protocol.CLASS_DISCOVERY:
            self._handle_discovery(subtype, data)
        elif frame_class == protocol.CLASS_TELEMETRY:
            if subtype == protocol.SUBTYPE_TELEMETRY:
                self._handle_telemetry(node_field, data)

    def _handle_discovery(self, subtype: int, data: bytes) -> None:
        if subtype == protocol.SUBTYPE_HELLO:
            self._handle_hello(data)
        elif subtype == protocol.SUBTYPE_ASSIGN_ACK:
            decoded = protocol.decode_assign_ack(data)
            if decoded is not None:
                self._registry.record_presence("ASSIGN_ACK", *decoded)
        elif subtype == protocol.SUBTYPE_HEARTBEAT:
            decoded = protocol.decode_heartbeat(data)
            if decoded is not None:
                self._registry.record_presence("HEARTBEAT", *decoded)

    def _handle_hello(self, data: bytes) -> None:
        decoded = protocol.decode_hello(data)
        if decoded is None:
            logger.warning("Ignoring malformed HELLO")
            return
        token, node_type_code, fw_version, protocol_version = decoded
        adoption = self._registry.adopt_hello(
            token, node_type_code, fw_version, protocol_version
        )
        if adoption is None:
            return
        self._send_assign(token, adoption.node_id)

    def _handle_telemetry(self, node_id: int, data: bytes) -> None:
        decoded = protocol.decode_telemetry(data)
        if decoded is None:
            return
        self._router.route_environment_telemetry(node_id, decoded)

    def _send_assign(self, token: bytes, assigned_id: int) -> None:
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
        self._publish_frame("tx", can_id, payload, "ASSIGN")

    def _publish_frame(
        self,
        direction: CanFrameDirection,
        can_id: int,
        data: bytes,
        label: str | None = None,
    ) -> None:
        if self._tap is None:
            return
        try:
            self._tap.publish(direction, can_id, data, label)
        except Exception:
            logger.exception("Failed to publish CAN frame to tap")
