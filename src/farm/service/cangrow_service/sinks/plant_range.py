"""Track each plant's observed soil moisture and temperature ranges.

Plant telemetry workers only enqueue valid readings. A single writer thread owns
the database session and updates the plant's observed min/max columns when a
sample sets a new low or high.
"""

import logging
import queue
import threading
from dataclasses import dataclass

from sqlalchemy import Engine
from sqlalchemy.exc import SQLAlchemyError

from cangrow_service.sample import PlantSample
from shared.db import open_session
from shared.models.plant import Plant

logger = logging.getLogger(__name__)

DEFAULT_QUEUE_SIZE = 1000
DEFAULT_BATCH_SIZE = 100
DEFAULT_STOP_TIMEOUT_SECONDS = 5.0

_SENTINEL = object()


@dataclass(slots=True)
class _ObservedRanges:
    moisture_min: float | None = None
    moisture_max: float | None = None
    temperature_min: float | None = None
    temperature_max: float | None = None

    def add(self, soil_moisture: float | None, soil_temperature: float | None) -> None:
        if soil_moisture is not None:
            self.moisture_min = _lower(self.moisture_min, soil_moisture)
            self.moisture_max = _higher(self.moisture_max, soil_moisture)
        if soil_temperature is not None:
            self.temperature_min = _lower(self.temperature_min, soil_temperature)
            self.temperature_max = _higher(self.temperature_max, soil_temperature)

    def covered_by(self, stored: "_ObservedRanges") -> bool:
        return (
            _within(self.moisture_min, stored.moisture_min, stored.moisture_max)
            and _within(self.temperature_min, stored.temperature_min, stored.temperature_max)
        )


def _lower(current: float | None, value: float) -> float:
    if current is None or value < current:
        return value
    return current


def _higher(current: float | None, value: float) -> float:
    if current is None or value > current:
        return value
    return current


def _within(value: float | None, minimum: float | None, maximum: float | None) -> bool:
    if value is None:
        return True
    if minimum is None or maximum is None:
        return False
    return minimum <= value <= maximum


class PlantRangeWriter:
    """Owns the queue and the only thread that updates plant observed ranges."""

    def __init__(
        self,
        engine: Engine,
        maxsize: int = DEFAULT_QUEUE_SIZE,
        batch_size: int = DEFAULT_BATCH_SIZE,
    ) -> None:
        self._engine = engine
        self._batch_size = batch_size
        self._queue: queue.Queue[
            tuple[int, float | None, float | None] | object
        ] = queue.Queue(maxsize=maxsize)
        self._stopped = threading.Event()
        self._ranges: dict[int, _ObservedRanges] = {}
        self._thread = threading.Thread(
            target=self._run,
            name="plant-range-writer",
            daemon=True,
        )

    def start(self) -> None:
        self._thread.start()

    def enqueue(self, sample: PlantSample) -> None:
        if sample.sensor_fault:
            return
        if sample.soil_moisture is None and sample.soil_temperature is None:
            return
        if self._stopped.is_set():
            logger.warning(
                "Plant range writer already stopped; dropping sample for plant %s",
                sample.plant_id,
            )
            return
        try:
            self._queue.put_nowait(
                (
                    sample.plant_id,
                    None if sample.soil_moisture is None else float(sample.soil_moisture),
                    None if sample.soil_temperature is None else float(sample.soil_temperature),
                )
            )
        except queue.Full:
            logger.warning(
                "Plant range queue full; dropping sample for plant %s",
                sample.plant_id,
            )

    def stop(self, timeout: float = DEFAULT_STOP_TIMEOUT_SECONDS) -> None:
        self._stopped.set()
        try:
            self._queue.put(_SENTINEL, timeout=timeout)
        except queue.Full:
            logger.warning(
                "Plant range queue full on shutdown; queued updates may be lost"
            )
        self._thread.join(timeout)
        if self._thread.is_alive():
            logger.warning(
                "Plant range writer still running after %.1fs", timeout
            )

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

    def _write_batch(
        self, batch: list[tuple[int, float | None, float | None]]
    ) -> None:
        observed: dict[int, _ObservedRanges] = {}
        for plant_id, soil_moisture, soil_temperature in batch:
            ranges = observed.get(plant_id)
            if ranges is None:
                ranges = _ObservedRanges()
                observed[plant_id] = ranges
            ranges.add(soil_moisture, soil_temperature)

        pending: dict[int, _ObservedRanges] = {}
        for plant_id, ranges in observed.items():
            cached = self._ranges.get(plant_id)
            if cached is not None and ranges.covered_by(cached):
                continue
            pending[plant_id] = ranges
        if not pending:
            return

        try:
            ranges: dict[int, _ObservedRanges] = {}
            changed = False
            with open_session(self._engine) as session:
                for plant_id, seen in pending.items():
                    plant = session.get(Plant, plant_id)
                    if plant is None or not plant.is_active:
                        continue
                    current = _ObservedRanges(
                        moisture_min=plant.soil_moisture_min,
                        moisture_max=plant.soil_moisture_max,
                        temperature_min=plant.soil_temperature_min,
                        temperature_max=plant.soil_temperature_max,
                    )
                    updated = _ObservedRanges(
                        moisture_min=_lower(current.moisture_min, seen.moisture_min)
                        if seen.moisture_min is not None
                        else current.moisture_min,
                        moisture_max=_higher(current.moisture_max, seen.moisture_max)
                        if seen.moisture_max is not None
                        else current.moisture_max,
                        temperature_min=_lower(
                            current.temperature_min, seen.temperature_min
                        )
                        if seen.temperature_min is not None
                        else current.temperature_min,
                        temperature_max=_higher(
                            current.temperature_max, seen.temperature_max
                        )
                        if seen.temperature_max is not None
                        else current.temperature_max,
                    )
                    ranges[plant_id] = updated
                    if updated == current:
                        continue
                    plant.soil_moisture_min = updated.moisture_min
                    plant.soil_moisture_max = updated.moisture_max
                    plant.soil_temperature_min = updated.temperature_min
                    plant.soil_temperature_max = updated.temperature_max
                    session.add(plant)
                    changed = True
                    logger.info(
                        "Plant %d ranges now moisture %s–%s, soil temp %s–%s °C",
                        plant_id,
                        updated.moisture_min,
                        updated.moisture_max,
                        updated.temperature_min,
                        updated.temperature_max,
                    )
                if changed:
                    session.commit()
            self._ranges.update(ranges)
        except SQLAlchemyError:
            logger.warning(
                "Failed to update plant observed ranges", exc_info=True
            )
        except Exception:
            logger.exception("Unexpected error updating plant observed ranges")


class PlantRangeSink:
    """Plant sink that records observed soil moisture/temperature extremes."""

    def __init__(
        self,
        engine: Engine,
        *,
        queue_size: int = DEFAULT_QUEUE_SIZE,
        batch_size: int = DEFAULT_BATCH_SIZE,
    ) -> None:
        self._writer = PlantRangeWriter(
            engine, maxsize=queue_size, batch_size=batch_size
        )

    def start(self) -> None:
        self._writer.start()

    def on_sample(self, sample: PlantSample) -> None:
        self._writer.enqueue(sample)

    def flush(self, plant_id: int) -> None:
        """Nothing is buffered per plant: samples update the DB as they arrive."""

    def close(self) -> None:
        self._writer.stop()
