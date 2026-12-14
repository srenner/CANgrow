"""Effective firehose intervals for the nodes this process simulates.

One system-wide default plus per-node rows in `node_rate`. A poller thread
refreshes the overrides so a dial change applies without restarting.
"""

import logging
import threading

from sqlalchemy import Engine
from sqlmodel import Session, select

from shared.models.node_rate import ENVIRONMENT_KIND, NodeRate
from shared.rates import validate_interval_ms

logger = logging.getLogger(__name__)

RATE_POLL_SECONDS = 5.0


class NodeRates:
    """System default interval with per-environment overrides on top."""

    def __init__(self, default_interval_ms: int, environment_ids: list[int]) -> None:
        self._default_interval_ms = default_interval_ms
        self._environment_ids = set(environment_ids)
        self._overrides: dict[int, int] = {}

    @property
    def default_interval_ms(self) -> int:
        return self._default_interval_ms

    def interval_ms(self, environment_id: int) -> int:
        return self._overrides.get(environment_id, self._default_interval_ms)

    def interval_seconds(self, environment_id: int) -> float:
        return self.interval_ms(environment_id) / 1000.0

    def refresh(self, engine: Engine) -> None:
        """Re-read overrides. Only rows for the simulated environments matter."""
        if self._environment_ids:
            with Session(engine) as session:
                rows = session.exec(
                    select(NodeRate)
                    .where(NodeRate.kind == ENVIRONMENT_KIND)
                    .where(NodeRate.node_id.in_(self._environment_ids))
                ).all()
            overrides: dict[int, int] = {}
            for row in rows:
                try:
                    overrides[row.node_id] = validate_interval_ms(row.interval_ms)
                except ValueError:
                    # A hand-edited row must not turn into a busy loop.
                    logger.warning(
                        "Ignoring %d ms firehose interval for environment %s",
                        row.interval_ms,
                        row.node_id,
                    )
        else:
            overrides = {}

        if overrides != self._overrides:
            shown = ", ".join(
                f"{node_id}: {interval_ms} ms"
                for node_id, interval_ms in sorted(overrides.items())
            ) or "none"
            logger.info(
                "Firehose overrides: %s (default %d ms)",
                shown,
                self._default_interval_ms,
            )
            self._overrides = overrides


def start_rate_poller(
    engine: Engine,
    rates: NodeRates,
    stop_event: threading.Event,
) -> threading.Thread:
    """Poll overrides in the background; a database error must not stop sampling."""

    def _run() -> None:
        while not stop_event.is_set():
            try:
                rates.refresh(engine)
            except Exception:
                logger.exception("Failed to refresh firehose rates")
            stop_event.wait(RATE_POLL_SECONDS)

    thread = threading.Thread(target=_run, name="rate-poller", daemon=True)
    thread.start()
    return thread
