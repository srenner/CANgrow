"""Stream samples to the Farm API live endpoint."""

import logging
import time
from dataclasses import dataclass, field

import requests

from cangrow_service.sample import Sample

logger = logging.getLogger(__name__)

REQUEST_TIMEOUT_SECONDS = 5
SUMMARY_INTERVAL_SECONDS = 10.0
FAILURE_LOG_INTERVAL_SECONDS = 60.0


@dataclass(slots=True)
class _EnvironmentStats:
    """Per-environment counters.

    Each environment id is driven by exactly one worker thread, so these fields
    need no lock.
    """

    sent: int = 0
    failures: int = 0
    last_summary: float = field(default_factory=time.monotonic)
    last_failure_log: float = 0.0


class LiveApiSink:
    """POST every sample to the API, tolerating an unavailable API."""

    def __init__(
        self,
        endpoint: str,
        interval_seconds: float,
        environment_ids: list[int],
    ) -> None:
        self._endpoint = endpoint
        self._interval_seconds = interval_seconds
        self._environment_ids = list(environment_ids)
        self._stats: dict[int, _EnvironmentStats] = {}
        self._session = requests.Session()

    def start(self) -> None:
        for environment_id in self._environment_ids:
            self._stats[environment_id] = _EnvironmentStats()
            logger.info(
                "Environment %s: streaming to %s every %.3fs",
                environment_id,
                self._endpoint,
                self._interval_seconds,
            )

    def on_sample(self, sample: Sample) -> None:
        stats = self._stats.setdefault(sample.environment_id, _EnvironmentStats())
        try:
            response = self._session.post(
                self._endpoint,
                json=sample.to_payload(),
                timeout=REQUEST_TIMEOUT_SECONDS,
            )
            response.raise_for_status()
            stats.sent += 1
            if stats.failures:
                logger.info(
                    "Environment %s: recovered after %d failed posts",
                    sample.environment_id,
                    stats.failures,
                )
                stats.failures = 0
        except requests.RequestException as exc:
            stats.failures += 1
            now = time.monotonic()
            if (
                stats.failures == 1
                or now - stats.last_failure_log >= FAILURE_LOG_INTERVAL_SECONDS
            ):
                logger.warning(
                    "Environment %s: post failed (%s); retrying",
                    sample.environment_id,
                    exc,
                )
                stats.last_failure_log = now

        self._log_summary(sample, stats)

    def _log_summary(self, sample: Sample, stats: _EnvironmentStats) -> None:
        now = time.monotonic()
        if now - stats.last_summary < SUMMARY_INTERVAL_SECONDS:
            return
        logger.info(
            "Environment %s: %d sent, %d failed, last temp=%.1f°C "
            "humidity=%.0f%% gas=%.0f ppm light=%s heat=%s",
            sample.environment_id,
            stats.sent,
            stats.failures,
            sample.temperature,
            sample.humidity,
            sample.gas,
            sample.light_status,
            sample.heat_status,
        )
        stats.last_summary = now

    def flush(self, environment_id: int) -> None:
        """Nothing is buffered: every sample is posted immediately."""

    def close(self) -> None:
        for environment_id in sorted(self._stats):
            stats = self._stats[environment_id]
            logger.info(
                "Environment %s: stopped after %d sent, %d failed",
                environment_id,
                stats.sent,
                stats.failures,
            )
        self._session.close()
