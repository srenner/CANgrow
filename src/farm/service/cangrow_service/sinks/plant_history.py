"""Persist one aggregated plant history row per plant per closed minute."""

import logging
import queue
import threading

from sqlalchemy import Engine
from sqlalchemy.exc import SQLAlchemyError

from cangrow_service.sample import PlantSample
from shared.db import open_session
from shared.models.plant_history import PlantHistory

logger = logging.getLogger(__name__)

MINUTE_MS = 60_000
DEFAULT_QUEUE_SIZE = 1000
DEFAULT_BATCH_SIZE = 100
DEFAULT_STOP_TIMEOUT_SECONDS = 5.0

_SENTINEL = object()


class PlantHistoryWriter:
    """Owns the queue and the only thread that writes plant history rows."""

    def __init__(
        self,
        engine: Engine,
        maxsize: int = DEFAULT_QUEUE_SIZE,
        batch_size: int = DEFAULT_BATCH_SIZE,
    ) -> None:
        self._engine = engine
        self._batch_size = batch_size
        self._queue: queue.Queue[tuple[int, PlantSample] | object] = queue.Queue(
            maxsize=maxsize
        )
        self._stopped = threading.Event()
        self._thread = threading.Thread(
            target=self._run,
            name="plant-history-writer",
            daemon=True,
        )

    def start(self) -> None:
        self._thread.start()

    def enqueue(self, minute_start_ms: int, sample: PlantSample) -> None:
        if self._stopped.is_set():
            logger.warning(
                "Plant history writer already stopped; dropping minute %d for plant %s",
                minute_start_ms,
                sample.plant_id,
            )
            return
        try:
            self._queue.put_nowait((minute_start_ms, sample))
        except queue.Full:
            logger.warning(
                "Plant history queue full; dropping minute %d for plant %s",
                minute_start_ms,
                sample.plant_id,
            )

    def stop(self, timeout: float = DEFAULT_STOP_TIMEOUT_SECONDS) -> None:
        self._stopped.set()
        try:
            self._queue.put(_SENTINEL, timeout=timeout)
        except queue.Full:
            logger.warning("Plant history queue full on shutdown; queued rows may be lost")
        self._thread.join(timeout)
        if self._thread.is_alive():
            logger.warning("Plant history writer still running after %.1fs", timeout)

    def _run(self) -> None:
        while True:
            item = self._queue.get()
            if item is _SENTINEL:
                return
            batch = [item]
            while len(batch) < self._batch_size:
                try:
                    following = self._queue.get_nowait()
                except queue.Empty:
                    break
                if following is _SENTINEL:
                    self._write_batch(batch)
                    return
                batch.append(following)
            self._write_batch(batch)

    def _write_batch(self, batch: list[tuple[int, PlantSample]]) -> None:
        try:
            records = [
                PlantHistory(
                    plant_id=sample.plant_id,
                    soil_moisture=sample.soil_moisture,
                    soil_temperature=sample.soil_temperature,
                    datetime=minute_start_ms,
                )
                for minute_start_ms, sample in batch
            ]
            with open_session(self._engine) as session:
                session.add_all(records)
                session.commit()
        except SQLAlchemyError:
            logger.warning(
                "Failed to persist %d plant history rows", len(batch), exc_info=True
            )
        except Exception:
            logger.exception(
                "Unexpected error persisting %d plant history rows", len(batch)
            )


class PlantMinuteAggregator:
    """Keeps the last sample of the current minute for one plant."""

    def __init__(self, plant_id: int, writer: PlantHistoryWriter) -> None:
        self._plant_id = plant_id
        self._writer = writer
        self._minute_start_ms: int | None = None
        self._sample: PlantSample | None = None

    def add(self, sample: PlantSample) -> None:
        minute_start_ms = (
            int(sample.captured_at.timestamp() * 1000) // MINUTE_MS * MINUTE_MS
        )
        if (
            self._minute_start_ms is not None
            and minute_start_ms != self._minute_start_ms
            and self._sample is not None
        ):
            self._writer.enqueue(self._minute_start_ms, self._sample)
        self._minute_start_ms = minute_start_ms
        self._sample = sample

    def flush(self) -> None:
        if self._minute_start_ms is not None and self._sample is not None:
            self._writer.enqueue(self._minute_start_ms, self._sample)
            self._sample = None


class PlantHistorySink:
    """Minute-bucketed plant persistence sink backed by one writer thread."""

    def __init__(
        self,
        engine: Engine,
        *,
        queue_size: int = DEFAULT_QUEUE_SIZE,
        batch_size: int = DEFAULT_BATCH_SIZE,
    ) -> None:
        self._writer = PlantHistoryWriter(
            engine, maxsize=queue_size, batch_size=batch_size
        )
        self._lock = threading.Lock()
        self._aggregators: dict[int, PlantMinuteAggregator] = {}

    def start(self) -> None:
        self._writer.start()

    def on_sample(self, sample: PlantSample) -> None:
        with self._lock:
            aggregator = self._aggregators.get(sample.plant_id)
            if aggregator is None:
                aggregator = PlantMinuteAggregator(sample.plant_id, self._writer)
                self._aggregators[sample.plant_id] = aggregator
        aggregator.add(sample)

    def flush(self, plant_id: int) -> None:
        with self._lock:
            aggregator = self._aggregators.get(plant_id)
        if aggregator is not None:
            aggregator.flush()

    def close(self) -> None:
        with self._lock:
            aggregators = list(self._aggregators.values())
        for aggregator in aggregators:
            aggregator.flush()
        self._writer.stop()
