"""Stream plant soil samples to the Farm API live endpoint."""

import logging
import time
from dataclasses import dataclass, field

import requests

from cangrow_service.sample import PlantSample

logger = logging.getLogger(__name__)

REQUEST_TIMEOUT_SECONDS = 5
SUMMARY_INTERVAL_SECONDS = 10.0
FAILURE_LOG_INTERVAL_SECONDS = 60.0


@dataclass(slots=True)
class _PlantStats:
    sent: int = 0
    failures: int = 0
    last_summary: float = field(default_factory=time.monotonic)
    last_failure_log: float = 0.0


class PlantLiveApiSink:
    """POST every plant sample to the API, tolerating an unavailable API."""

    def __init__(self, endpoint: str) -> None:
        self._endpoint = endpoint
        self._stats: dict[int, _PlantStats] = {}
        self._session = requests.Session()

    def start(self) -> None:
        logger.info("Plant soil readings: streaming to %s", self._endpoint)

    def on_sample(self, sample: PlantSample) -> None:
        stats = self._stats.setdefault(sample.plant_id, _PlantStats())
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
                    "Plant %s: recovered after %d failed posts",
                    sample.plant_id,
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
                    "Plant %s: post failed (%s); retrying",
                    sample.plant_id,
                    exc,
                )
                stats.last_failure_log = now

        self._log_summary(sample, stats)

    def _log_summary(self, sample: PlantSample, stats: _PlantStats) -> None:
        now = time.monotonic()
        if now - stats.last_summary < SUMMARY_INTERVAL_SECONDS:
            return
        logger.info(
            "Plant %s: %d sent, %d failed, last moisture=%s temp=%s fault=%s",
            sample.plant_id,
            stats.sent,
            stats.failures,
            sample.soil_moisture,
            sample.soil_temperature,
            sample.sensor_fault,
        )
        stats.last_summary = now

    def flush(self, plant_id: int) -> None:
        """Nothing is buffered: every sample is posted immediately."""

    def close(self) -> None:
        for plant_id in sorted(self._stats):
            stats = self._stats[plant_id]
            logger.info(
                "Plant %s: stopped after %d sent, %d failed",
                plant_id,
                stats.sent,
                stats.failures,
            )
        self._session.close()
