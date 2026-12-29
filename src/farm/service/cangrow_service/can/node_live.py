"""Publish live node state snapshots from the CAN service to the API."""

import logging
import threading
import time

import requests

from cangrow_service.can.registry import NodeRegistry

logger = logging.getLogger(__name__)

PUBLISH_INTERVAL_MS = 1_000
REQUEST_TIMEOUT_MS = 2_000
FAILURE_LOG_INTERVAL_MS = 60_000


class NodeLivePublisher:
    """Best-effort periodic snapshot of live node state over HTTP."""

    def __init__(self, endpoint: str, registry: NodeRegistry) -> None:
        self._endpoint = endpoint
        self._registry = registry
        self._stop = threading.Event()
        self._session = requests.Session()
        self._last_failure_log = 0.0
        self._thread = threading.Thread(
            target=self._run,
            name="can-node-live-publisher",
            daemon=True,
        )

    def start(self) -> None:
        self._thread.start()

    def close(self) -> None:
        self._stop.set()
        if self._thread.is_alive():
            self._thread.join(timeout=REQUEST_TIMEOUT_MS / 1000 + 1)
            if self._thread.is_alive():
                logger.warning("Node live publisher still running after close")
        self._session.close()

    def _run(self) -> None:
        self._publish()
        while not self._stop.wait(PUBLISH_INTERVAL_MS / 1000):
            self._publish()

    def _publish(self) -> None:
        states = [
            state.model_dump()
            for state in self._registry.live_states()
        ]
        try:
            response = self._session.post(
                self._endpoint,
                json=states,
                timeout=REQUEST_TIMEOUT_MS / 1000,
            )
            response.raise_for_status()
        except requests.RequestException as exc:
            now = time.monotonic()
            if (
                self._last_failure_log == 0.0
                or now - self._last_failure_log >= FAILURE_LOG_INTERVAL_MS / 1000
            ):
                logger.warning(
                    "Node live snapshot to %s failed (%s)",
                    self._endpoint,
                    exc,
                )
                self._last_failure_log = now
