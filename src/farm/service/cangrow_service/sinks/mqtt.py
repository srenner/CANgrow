"""Publish samples to MQTT: every reading on `raw`, throttled state retained.

Workers only enqueue; a single writer thread owns the paho client so a slow or
missing broker never blocks the sample loop.
"""

import json
import logging
import os
import queue
import threading
import time

import paho.mqtt.client as mqtt

from cangrow_service.sample import Sample
from shared.mqtt import SERVICE_STATUS_TOPIC, raw_topic, state_topic

logger = logging.getLogger(__name__)

DEFAULT_QUEUE_SIZE = 1000
DEFAULT_STATE_INTERVAL_SECONDS = 0.2
KEEPALIVE_SECONDS = 30
RECONNECT_DELAY_SECONDS = 5.0
DROP_LOG_INTERVAL_SECONDS = 60.0
CLOSE_TIMEOUT_SECONDS = 5.0

_SENTINEL = object()


class MqttSink:
    """Publish each sample at the UI rate and the raw rate."""

    def __init__(
        self,
        host: str,
        port: int,
        environment_ids: list[int],
        *,
        state_interval_seconds: float = DEFAULT_STATE_INTERVAL_SECONDS,
        queue_size: int = DEFAULT_QUEUE_SIZE,
    ) -> None:
        self._host = host
        self._port = port
        self._environment_ids = list(environment_ids)
        self._state_interval_seconds = state_interval_seconds
        self._queue: queue.Queue[Sample | object] = queue.Queue(maxsize=queue_size)
        self._last_state: dict[int, float] = {}
        self._last_connect_attempt = 0.0
        self._dropped = 0
        self._last_drop_log = 0.0
        self._client = mqtt.Client(
            mqtt.CallbackAPIVersion.VERSION2,
            client_id=f"cangrow-service-{os.getpid()}",
        )
        self._client.will_set(SERVICE_STATUS_TOPIC, "offline", qos=1, retain=True)
        self._client.on_connect = self._on_connect
        self._thread = threading.Thread(
            target=self._run,
            name="mqtt-writer",
            daemon=True,
        )

    def is_connected(self) -> bool:
        return self._client.is_connected()

    def start(self) -> None:
        logger.info(
            "Publishing %d environment(s) to MQTT at %s:%s",
            len(self._environment_ids),
            self._host,
            self._port,
        )
        # Start the retry clock now: a manual reconnect while `connect_async` is
        # still in flight opens a second session and logs a duplicate connect.
        self._last_connect_attempt = time.monotonic()
        self._client.connect_async(self._host, self._port, keepalive=KEEPALIVE_SECONDS)
        self._client.loop_start()
        self._thread.start()

    def on_sample(self, sample: Sample) -> None:
        try:
            self._queue.put_nowait(sample)
        except queue.Full:
            self._dropped += 1
            now = time.monotonic()
            if now - self._last_drop_log >= DROP_LOG_INTERVAL_SECONDS:
                logger.warning("MQTT queue full; dropped %d samples", self._dropped)
                self._dropped = 0
                self._last_drop_log = now

    def flush(self, environment_id: int) -> None:
        """Nothing is buffered per environment: samples publish as they arrive."""

    def close(self) -> None:
        try:
            self._queue.put(_SENTINEL, timeout=CLOSE_TIMEOUT_SECONDS)
        except queue.Full:
            logger.warning("MQTT queue full on shutdown; queued samples may be lost")
        self._thread.join(CLOSE_TIMEOUT_SECONDS)
        if self._thread.is_alive():
            logger.warning("MQTT writer still running after %.0fs", CLOSE_TIMEOUT_SECONDS)
        self._client.publish(SERVICE_STATUS_TOPIC, "offline", qos=1, retain=True)
        self._client.disconnect()
        self._client.loop_stop()

    def _on_connect(self, client, userdata, flags, reason_code, properties) -> None:
        if reason_code.is_failure:
            logger.warning("MQTT connection refused: %s", reason_code)
            return
        logger.info("MQTT connected to %s:%s", self._host, self._port)
        client.publish(SERVICE_STATUS_TOPIC, "online", qos=1, retain=True)

    def _run(self) -> None:
        while True:
            item = self._queue.get()
            if item is _SENTINEL:
                return
            try:
                self._publish(item)
            except Exception:
                # A dead writer thread would stop publishing with no trace.
                logger.exception(
                    "Unexpected error publishing environment %s", item.environment_id
                )

    def _publish(self, sample: Sample) -> None:
        if not self._ensure_connected():
            return

        payload = json.dumps(sample.to_reading().model_dump())
        info = self._client.publish(
            raw_topic(sample.environment_id), payload, qos=0, retain=False
        )
        if info.rc != mqtt.MQTT_ERR_SUCCESS:
            logger.warning(
                "Environment %s: raw publish failed (%s)",
                sample.environment_id,
                mqtt.error_string(info.rc),
            )

        now = time.monotonic()
        last = self._last_state.get(sample.environment_id, 0.0)
        if now - last < self._state_interval_seconds:
            return
        info = self._client.publish(
            state_topic(sample.environment_id), payload, qos=1, retain=True
        )
        if info.rc == mqtt.MQTT_ERR_SUCCESS:
            self._last_state[sample.environment_id] = now
        else:
            logger.warning(
                "Environment %s: state publish failed (%s)",
                sample.environment_id,
                mqtt.error_string(info.rc),
            )

    def _ensure_connected(self) -> bool:
        """Reconnect from the writer thread; paho's loop does not do it for us."""
        if self._client.is_connected():
            return True
        now = time.monotonic()
        if now - self._last_connect_attempt < RECONNECT_DELAY_SECONDS:
            return False
        self._last_connect_attempt = now
        try:
            self._client.reconnect()
        except (OSError, ValueError) as exc:
            logger.warning("MQTT reconnect failed: %s", exc)
            return False
        return self._client.is_connected()
