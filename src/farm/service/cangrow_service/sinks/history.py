"""Persist one aggregated history row per environment per closed minute.

Environment workers only enqueue; a single writer thread owns the database
session. SQLite allows one writer at a time anyway, so this removes lock
contention and keeps a slow database from stalling the sample loop.
"""

import logging
import queue
import threading

from sqlalchemy import Engine
from sqlalchemy.exc import SQLAlchemyError

from cangrow_service.sample import Sample
from shared.db import open_session
from shared.models.environment_history import EnvironmentHistory

logger = logging.getLogger(__name__)

MINUTE_MS = 60_000
DEFAULT_QUEUE_SIZE = 1000
DEFAULT_BATCH_SIZE = 100
DEFAULT_STOP_TIMEOUT_SECONDS = 5.0

_SENTINEL = object()


class HistoryWriter:
    """Owns the queue and the only thread that writes history rows."""

    def __init__(
        self,
        engine: Engine,
        maxsize: int = DEFAULT_QUEUE_SIZE,
        batch_size: int = DEFAULT_BATCH_SIZE,
    ) -> None:
        self._engine = engine
        self._batch_size = batch_size
        self._queue: queue.Queue[tuple[int, Sample] | object] = queue.Queue(
            maxsize=maxsize
        )
        self._stopped = threading.Event()
        self._thread = threading.Thread(
            target=self._run,
            name="history-writer",
            daemon=True,
        )

    def start(self) -> None:
        self._thread.start()

    def enqueue(self, minute_start_ms: int, sample: Sample) -> None:
        if self._stopped.is_set():
            logger.warning(
                "History writer already stopped; dropping minute %d for environment %s",
                minute_start_ms,
                sample.environment_id,
            )
            return
        try:
            self._queue.put_nowait((minute_start_ms, sample))
        except queue.Full:
            # Blocking here would let a stuck database stall the sample loop.
            logger.warning(
                "History queue full; dropping minute %d for environment %s",
                minute_start_ms,
                sample.environment_id,
            )

    def stop(self, timeout: float = DEFAULT_STOP_TIMEOUT_SECONDS) -> None:
        self._stopped.set()
        try:
            self._queue.put(_SENTINEL, timeout=timeout)
        except queue.Full:
            logger.warning("History queue full on shutdown; queued rows may be lost")
        self._thread.join(timeout)
        if self._thread.is_alive():
            logger.warning("History writer still running after %.1fs", timeout)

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

    def _write_batch(self, batch: list[tuple[int, Sample]]) -> None:
        try:
            records = [
                EnvironmentHistory(
                    environment_id=sample.environment_id,
                    light_status=sample.light_status,
                    heat_status=sample.heat_status,
                    temperature=sample.temperature,
                    humidity=sample.humidity,
                    gas=sample.gas,
                    datetime=minute_start_ms,
                )
                for minute_start_ms, sample in batch
            ]
            with open_session(self._engine) as session:
                session.add_all(records)
                session.commit()
        except SQLAlchemyError:
            logger.warning(
                "Failed to persist %d history rows", len(batch), exc_info=True
            )
        except Exception:
            # A bug in one batch must not kill the writer for the whole run.
            logger.exception("Unexpected error persisting %d history rows", len(batch))


class MinuteAggregator:
    """Keeps the last sample of the current minute for one environment."""

    def __init__(self, environment_id: int, writer: HistoryWriter) -> None:
        self._environment_id = environment_id
        self._writer = writer
        self._minute_start_ms: int | None = None
        self._sample: Sample | None = None

    def add(self, sample: Sample) -> None:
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
        """Enqueue a partially collected minute; safe to call repeatedly."""
        if self._minute_start_ms is not None and self._sample is not None:
            self._writer.enqueue(self._minute_start_ms, self._sample)
            self._sample = None


class HistorySink:
    """Minute-bucketed persistence sink backed by a single writer thread."""

    def __init__(
        self,
        engine: Engine,
        environment_ids: list[int],
        queue_size: int = DEFAULT_QUEUE_SIZE,
        batch_size: int = DEFAULT_BATCH_SIZE,
    ) -> None:
        self._writer = HistoryWriter(engine, maxsize=queue_size, batch_size=batch_size)
        self._lock = threading.Lock()
        # One aggregator per environment; CAN-linked environments are added on
        # first sample so a node linked from the UI needs no service restart.
        self._aggregators = {
            environment_id: MinuteAggregator(environment_id, self._writer)
            for environment_id in environment_ids
        }

    def start(self) -> None:
        self._writer.start()

    def on_sample(self, sample: Sample) -> None:
        with self._lock:
            aggregator = self._aggregators.get(sample.environment_id)
            if aggregator is None:
                aggregator = MinuteAggregator(sample.environment_id, self._writer)
                self._aggregators[sample.environment_id] = aggregator
        aggregator.add(sample)

    def flush(self, environment_id: int) -> None:
        with self._lock:
            aggregator = self._aggregators.get(environment_id)
        if aggregator is not None:
            aggregator.flush()

    def close(self) -> None:
        # Workers flush their own minute on exit; this catches crashed workers.
        with self._lock:
            aggregators = list(self._aggregators.values())
        for aggregator in aggregators:
            aggregator.flush()
        self._writer.stop()
