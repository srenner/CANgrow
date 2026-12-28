"""Periodic heartbeat from the CAN service to the Farm API."""

import logging
import threading
import time
from collections.abc import Callable

import requests

from cangrow_service.config import ServiceConfig
from cangrow_service.sinks.base import Sink
from cangrow_service.sinks.mqtt import MqttSink
from cangrow_service.sinks.plant_mqtt import PlantMqttSink
from shared.models.system_status import ServiceHeartbeat as ServiceHeartbeatPayload
from shared.models.system_status import ServiceMode
from shared.service_status import (
    HEARTBEAT_INTERVAL_SECONDS,
    HEARTBEAT_PATH,
    HEARTBEAT_REQUEST_TIMEOUT_SECONDS,
)

logger = logging.getLogger(__name__)

FAILURE_LOG_INTERVAL_SECONDS = 60.0


class ServiceHeartbeat:
    """Posts the service mode and MQTT connection state on a timer."""

    def __init__(
        self,
        api_url: str,
        mode: ServiceMode,
        mqtt_connected: Callable[[], bool] | None = None,
        can_connected: Callable[[], bool] | None = None,
    ) -> None:
        self._url = f"{api_url.rstrip('/')}{HEARTBEAT_PATH}"
        self._mode = mode
        self._mqtt_connected = mqtt_connected
        self._can_connected = can_connected
        self._session = requests.Session()
        self._stop_event = threading.Event()
        self._started = False
        self._last_failure_log = 0.0
        self._thread = threading.Thread(
            target=self._run,
            name="service-heartbeat",
            daemon=True,
        )

    def start(self) -> None:
        self._started = True
        self._thread.start()

    def close(self) -> None:
        self._stop_event.set()
        if self._started:
            self._thread.join(timeout=HEARTBEAT_REQUEST_TIMEOUT_SECONDS + 1)
            if self._thread.is_alive():
                logger.warning("Service heartbeat thread still running after close")
        self._session.close()

    def _run(self) -> None:
        self._send_once()
        while not self._stop_event.wait(HEARTBEAT_INTERVAL_SECONDS):
            self._send_once()

    def _read_connected(
        self, callback: Callable[[], bool] | None, label: str
    ) -> bool | None:
        if callback is None:
            return None
        try:
            return bool(callback())
        except Exception:
            logger.exception("Failed to read %s connection state", label)
            return False

    def _send_once(self) -> None:
        payload = ServiceHeartbeatPayload(
            mode=self._mode,
            mqtt_connected=self._read_connected(self._mqtt_connected, "MQTT"),
            can_connected=self._read_connected(self._can_connected, "CAN"),
        )
        try:
            response = self._session.post(
                self._url,
                json=payload.model_dump(),
                timeout=HEARTBEAT_REQUEST_TIMEOUT_SECONDS,
            )
            response.raise_for_status()
        except requests.RequestException as exc:
            now = time.monotonic()
            if now - self._last_failure_log >= FAILURE_LOG_INTERVAL_SECONDS:
                logger.warning("Service heartbeat to %s failed (%s)", self._url, exc)
                self._last_failure_log = now


def build_service_heartbeat(
    config: ServiceConfig,
    sinks: list[Sink],
    can_connected: Callable[[], bool] | None = None,
) -> ServiceHeartbeat:
    mqtt_sink = next(
        (
            sink
            for sink in sinks
            if isinstance(sink, (MqttSink, PlantMqttSink))
        ),
        None,
    )
    return ServiceHeartbeat(
        config.api_url,
        config.sink,
        mqtt_sink.is_connected if mqtt_sink is not None else None,
        can_connected,
    )
