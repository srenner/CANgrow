"""Tap raw CAN frames and batch them to the Farm API for the bus terminal."""

import logging
import threading
import time
from collections import deque

import requests

from cangrow_service.can import protocol
from cangrow_service.can.node_stats import CanNodeStatsTracker
from shared.models.can_frame import CanFrameDirection, CanFrameMessage

BATCH_INTERVAL_SECONDS = 0.1
STATS_INTERVAL_SECONDS = 1.0
REQUEST_TIMEOUT_SECONDS = 2.0
FAILURE_LOG_INTERVAL_SECONDS = 60.0
MAX_QUEUED_FRAMES = 500

_DISCOVERY_LABELS = {
    protocol.SUBTYPE_HELLO: "HELLO",
    protocol.SUBTYPE_ASSIGN: "ASSIGN",
    protocol.SUBTYPE_ASSIGN_ACK: "ASSIGN_ACK",
    protocol.SUBTYPE_HEARTBEAT: "HEARTBEAT",
}

_COMMAND_LABELS = {
    protocol.CMD_ALL_OFF: "all-off",
    protocol.CMD_IDENTIFY: "identify",
    protocol.CMD_FACTORY_RESET: "factory-reset",
    protocol.CMD_FACTORY_RESET_NEW_TOKEN: "factory-reset-new-token",
    protocol.CMD_SET_HEARTBEAT: "set-heartbeat",
    protocol.CMD_REQUEST_STATE: "request-state",
    protocol.CMD_LIGHT_ON: "light-on",
    protocol.CMD_LIGHT_OFF: "light-off",
    protocol.CMD_HEAT_ON: "heat-on",
    protocol.CMD_HEAT_OFF: "heat-off",
    protocol.CMD_HUMIDITY_ON: "humidity-on",
    protocol.CMD_HUMIDITY_OFF: "humidity-off",
    protocol.CMD_SET_RELAYS: "set-relays",
    protocol.CMD_VALVE_ON: "valve-on",
    protocol.CMD_VALVE_OFF: "valve-off",
    protocol.CMD_PWM_SET: "pwm-set",
}

logger = logging.getLogger(__name__)

_STATUS_LABELS = {
    protocol.STATUS_OK: "ok",
    protocol.STATUS_UNKNOWN_NODE: "unknown node",
    protocol.STATUS_ID_CONFLICT: "id conflict",
    protocol.STATUS_REJECTED: "rejected",
    protocol.STATUS_REASSIGN: "reassign",
    protocol.STATUS_REVOKE: "revoke",
}


def _status_label(status: int) -> str:
    return _STATUS_LABELS.get(status, f"status {status}")


def frame_label(can_id: int) -> str:
    """Return a short decoded label for a CAN ID, or ``UNKNOWN``."""
    parsed = protocol.parse_id(can_id)
    if parsed is None:
        return "UNKNOWN"
    _priority, frame_class, _node_field, subtype = parsed
    if frame_class == protocol.CLASS_DISCOVERY:
        return _DISCOVERY_LABELS.get(subtype, "UNKNOWN")
    if frame_class == protocol.CLASS_COMMAND:
        name = _COMMAND_LABELS.get(subtype)
        return f"COMMAND {name}" if name else f"COMMAND 0x{subtype:02X}"
    if frame_class == protocol.CLASS_CONFIG:
        if subtype == protocol.SUBTYPE_VERSION:
            return "VERSION"
        if subtype == protocol.SUBTYPE_TIME:
            return "TIME"
        if subtype == protocol.SUBTYPE_DIAG:
            return "DIAG"
    if frame_class == protocol.CLASS_TELEMETRY and subtype == protocol.SUBTYPE_TELEMETRY:
        return "TELEMETRY"
    if frame_class == protocol.CLASS_TELEMETRY and subtype == protocol.SUBTYPE_PWM_TELEMETRY:
        return "PWM_TELEMETRY"
    return "UNKNOWN"


def frame_summary(
    can_id: int,
    data: bytes,
    node_type: str | None = None,
) -> str:
    """Return a human-readable summary of a frame payload, or ``""``."""
    parsed = protocol.parse_id(can_id)
    if parsed is None:
        return ""
    _priority, frame_class, _node_field, subtype = parsed

    if frame_class == protocol.CLASS_DISCOVERY:
        if subtype == protocol.SUBTYPE_HELLO:
            decoded = protocol.decode_hello(data)
            if decoded is None:
                return ""
            token, node_type_code, protocol_version = decoded
            type_label = protocol.NODE_TYPE_NAMES.get(
                node_type_code, f"type 0x{node_type_code:02X}"
            )
            return (
                f"token {protocol.token_to_string(token)}, {type_label}, "
                f"protocol v{protocol_version}"
            )
        if subtype == protocol.SUBTYPE_ASSIGN:
            decoded = protocol.decode_assign(data)
            if decoded is None:
                return ""
            token, status, assigned_id = decoded
            return (
                f"token {protocol.token_to_string(token)}, "
                f"{_status_label(status)}, node {assigned_id}"
            )
        if subtype == protocol.SUBTYPE_ASSIGN_ACK:
            decoded = protocol.decode_assign_ack(data)
            if decoded is None:
                return ""
            token, assigned_id, status = decoded
            return (
                f"token {protocol.token_to_string(token)}, node {assigned_id}, "
                f"{_status_label(status)}"
            )
        if subtype == protocol.SUBTYPE_HEARTBEAT:
            token = protocol.decode_heartbeat(data)
            if token is None:
                return ""
            return f"token {protocol.token_to_string(token)}"
        return ""

    if frame_class == protocol.CLASS_COMMAND:
        if subtype == protocol.CMD_SET_HEARTBEAT:
            decoded = protocol.decode_heartbeat_interval(data)
            if decoded is None:
                return ""
            interval_ms, seq = decoded
            return f"interval {interval_ms} ms, #{seq}"
        if subtype == protocol.CMD_PWM_SET:
            decoded = protocol.decode_pwm_set(data)
            if decoded is None:
                return ""
            index, duty, seq = decoded
            return f"pwm {index}, duty {duty}%, #{seq}"
        if subtype == protocol.CMD_SET_RELAYS:
            decoded = protocol.decode_command(data)
            if decoded is None:
                return ""
            state, seq = decoded
            outputs = ", ".join(
                f"{name} {'on' if state & flag else 'off'}"
                for name, flag in (
                    ("light", protocol.FLAG_LIGHT_ON),
                    ("heat", protocol.FLAG_HEAT_ON),
                    ("humidity", protocol.FLAG_HUMIDITY_ON),
                )
            )
            return f"{outputs}, #{seq}"
        decoded = protocol.decode_command(data)
        if decoded is None:
            return ""
        arg, seq = decoded
        return f"arg {arg}, #{seq}"

    if frame_class == protocol.CLASS_CONFIG:
        if subtype == protocol.SUBTYPE_VERSION:
            decoded = protocol.decode_version(data)
            if decoded is None:
                return ""
            build_seq, protocol_version = decoded
            return f"v{protocol_version}.{build_seq}"
        if subtype == protocol.SUBTYPE_TIME:
            epoch_ms = protocol.decode_time(data)
            if epoch_ms is None:
                return ""
            return f"epoch {epoch_ms} ms"
        if subtype == protocol.SUBTYPE_DIAG:
            decoded = protocol.decode_diag(data)
            if decoded is None:
                return ""
            uptime_s, loops, spikes, _flags = decoded
            saturated = " (saturated)" if spikes >= 255 else ""
            return f"uptime {uptime_s} s, loops {loops}, spikes {spikes}{saturated}"
        return ""

    if frame_class == protocol.CLASS_TELEMETRY:
        if subtype == protocol.SUBTYPE_PWM_TELEMETRY:
            decoded = protocol.decode_pwm_telemetry(data)
            if decoded is None:
                return ""
            index, duty, seq = decoded
            return f"pwm {index}, duty {duty}%, #{seq}"
        if subtype != protocol.SUBTYPE_TELEMETRY:
            return ""
        if node_type == "environment":
            decoded = protocol.decode_telemetry(data)
            if decoded is None:
                return ""
            temperature_centi, humidity_centi, gas_kohm, flags, seq = decoded
            return (
                f"{temperature_centi / 100:.2f} °C, "
                f"{humidity_centi / 100:.2f} % RH, {gas_kohm} kΩ, "
                f"flags 0x{flags:02X}, #{seq}"
            )
        if node_type == "plant":
            decoded = protocol.decode_plant_telemetry(data)
            if decoded is None:
                return ""
            soil_temp_centi, moisture_raw, flow_ml_per_min, flags, seq = decoded
            return (
                f"{soil_temp_centi / 100:.2f}°C, m{moisture_raw}, "
                f"{flow_ml_per_min}mL/min, 0x{flags:02X}, #{seq}"
            )
    return ""


class CanFrameTap:
    """Best-effort bounded frame stream from the CAN worker to the API.

    ``publish`` never blocks the CAN loop. When the API is slow or down, old
    frames are dropped and the newest batch is discarded on the next flush.
    """

    def __init__(
        self,
        endpoint: str,
        *,
        node_stats_endpoint: str | None = None,
        max_frames: int = MAX_QUEUED_FRAMES,
        batch_interval: float = BATCH_INTERVAL_SECONDS,
    ) -> None:
        self._endpoint = endpoint
        self._node_stats_endpoint = node_stats_endpoint
        self._node_stats = CanNodeStatsTracker()
        self._last_stats_sent = 0.0
        self._last_stats_failure_log = 0.0
        self._frames: deque[CanFrameMessage] = deque(maxlen=max_frames)
        self._lock = threading.Lock()
        self._wake = threading.Event()
        self._stop_event = threading.Event()
        self._batch_interval = batch_interval
        self._session = requests.Session()
        self._last_failure_log = 0.0
        self._started = False
        self._thread = threading.Thread(
            target=self._run,
            name="can-frame-tap",
            daemon=True,
        )

    def start(self) -> None:
        self._started = True
        self._thread.start()

    def close(self) -> None:
        self._stop_event.set()
        self._wake.set()
        if self._started:
            self._thread.join(timeout=REQUEST_TIMEOUT_SECONDS + 1)
            if self._thread.is_alive():
                logger.warning("CAN frame tap thread still running after close")
        self._session.close()

    def publish(
        self,
        direction: CanFrameDirection,
        can_id: int,
        data: bytes,
        label: str | None = None,
        node_record_id: int | None = None,
        node_type: str | None = None,
    ) -> None:
        timestamp = int(time.time() * 1000)
        frame = CanFrameMessage(
            timestamp=timestamp,
            direction=direction,
            can_id=can_id,
            data=bytes(data).hex().upper(),
            label=label or frame_label(can_id),
            summary=frame_summary(can_id, bytes(data), node_type),
            node_record_id=node_record_id,
        )
        if node_record_id is not None:
            self._node_stats.record(node_record_id, direction, timestamp)
        with self._lock:
            self._frames.append(frame)
        self._wake.set()

    def _run(self) -> None:
        while not self._stop_event.is_set():
            self._wake.wait(self._batch_interval)
            self._wake.clear()
            batch = self._drain()
            if batch:
                self._send(batch)
            now = time.monotonic()
            if now - self._last_stats_sent >= STATS_INTERVAL_SECONDS:
                self._send_node_stats()
                self._last_stats_sent = now

    def _drain(self) -> list[CanFrameMessage]:
        with self._lock:
            batch = list(self._frames)
            self._frames.clear()
        return batch

    def _send(self, batch: list[CanFrameMessage]) -> None:
        try:
            response = self._session.post(
                self._endpoint,
                json=[frame.model_dump() for frame in batch],
                timeout=REQUEST_TIMEOUT_SECONDS,
            )
            response.raise_for_status()
            self._last_failure_log = 0.0
        except requests.RequestException as exc:
            now = time.monotonic()
            if (
                self._last_failure_log == 0.0
                or now - self._last_failure_log >= FAILURE_LOG_INTERVAL_SECONDS
            ):
                logger.warning(
                    "CAN frame tap to %s failed (%s); dropping %d frame(s)",
                    self._endpoint,
                    exc,
                    len(batch),
                )
                self._last_failure_log = now

    def _send_node_stats(self) -> None:
        if not self._node_stats_endpoint:
            return
        reports = self._node_stats.snapshot()
        if not reports:
            return
        try:
            response = self._session.post(
                self._node_stats_endpoint,
                json=[report.model_dump() for report in reports],
                timeout=REQUEST_TIMEOUT_SECONDS,
            )
            response.raise_for_status()
            self._last_stats_failure_log = 0.0
        except requests.RequestException as exc:
            now = time.monotonic()
            if (
                self._last_stats_failure_log == 0.0
                or now - self._last_stats_failure_log >= FAILURE_LOG_INTERVAL_SECONDS
            ):
                logger.warning(
                    "CAN node stats tap to %s failed (%s)",
                    self._node_stats_endpoint,
                    exc,
                )
                self._last_stats_failure_log = now
