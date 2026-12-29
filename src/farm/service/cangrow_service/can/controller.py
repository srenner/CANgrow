"""Compatibility shim: the CAN controller was split into registry, router, worker."""

from cangrow_service.can.registry import NodeRegistry
from cangrow_service.can.router import TelemetryRouter
from cangrow_service.can.worker import CanWorker


class CanFarmController:
    """Old single-class entry point; delegates to the split components."""

    def __init__(self, engine, transport, sinks) -> None:
        registry = NodeRegistry(engine)
        self._worker = CanWorker(
            transport,
            registry,
            TelemetryRouter(registry, sinks),
        )

    def run(self, stop_event) -> None:
        self._worker.run(stop_event)

    def execute_command(
        self,
        command: str,
        node_id: int,
        arg: int = 0,
        *,
        interval_ms: int | None = None,
    ):
        return self._worker.execute_command(
            command, node_id, arg, interval_ms=interval_ms
        )


__all__ = ["CanFarmController"]
