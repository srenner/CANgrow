"""Sink interface implemented by every sample consumer."""

from typing import Protocol

from cangrow_service.sample import PlantSample, Sample


class Sink(Protocol):
    """Consumer of the sample stream.

    `start` runs once before any worker samples, `on_sample` is called from each
    environment worker thread, and `flush` releases any buffered partial state
    for one environment (called from that environment's worker on exit).
    `close` runs once on the main thread after every worker has stopped.
    """

    def start(self) -> None: ...

    def on_sample(self, sample: Sample) -> None: ...

    def flush(self, environment_id: int) -> None: ...

    def close(self) -> None: ...


class PlantSink(Protocol):
    """Consumer of the plant soil sample stream."""

    def start(self) -> None: ...

    def on_sample(self, sample: PlantSample) -> None: ...

    def flush(self, plant_id: int) -> None: ...

    def close(self) -> None: ...
