"""In-memory per-node CAN counters for the live Nodes page."""

import threading
import time
from collections import deque
from dataclasses import dataclass, field

from shared.models.can_frame import CanFrameDirection, CanNodeStatsReport

RATE_WINDOW_SECONDS = 5.0


@dataclass(slots=True)
class _NodeCounters:
    rx_frames: int = 0
    tx_frames: int = 0
    last_frame_at: int | None = None
    arrivals: deque[float] = field(default_factory=deque)


class CanNodeStatsTracker:
    """Counts frames attributed to each node since this service run started.

    Receive/transmit counters follow the node's perspective, matching the node
    cards on the Nodes page. Counters reset when the service restarts. Rates
    use a short rolling window;
    the last-frame timestamp remains after traffic stops so clients can show how
    long the node has been quiet. Called from the CAN worker and control threads.
    """

    def __init__(self, rate_window_seconds: float = RATE_WINDOW_SECONDS) -> None:
        self._rate_window_seconds = rate_window_seconds
        self._nodes: dict[int, _NodeCounters] = {}
        self._lock = threading.Lock()

    def record(
        self,
        node_record_id: int,
        direction: CanFrameDirection,
        timestamp_ms: int,
    ) -> None:
        now = time.monotonic()
        with self._lock:
            counters = self._nodes.setdefault(node_record_id, _NodeCounters())
            # Counters are from the node's perspective: farm TX is node RX,
            # and farm RX is node TX.
            if direction == "tx":
                counters.rx_frames += 1
            else:
                counters.tx_frames += 1
            counters.last_frame_at = timestamp_ms
            counters.arrivals.append(now)
            cutoff = now - self._rate_window_seconds
            while counters.arrivals and counters.arrivals[0] < cutoff:
                counters.arrivals.popleft()

    def snapshot(self) -> list[CanNodeStatsReport]:
        now = time.monotonic()
        cutoff = now - self._rate_window_seconds
        reports: list[CanNodeStatsReport] = []
        with self._lock:
            for node_record_id in sorted(self._nodes):
                counters = self._nodes[node_record_id]
                while counters.arrivals and counters.arrivals[0] < cutoff:
                    counters.arrivals.popleft()
                reports.append(
                    CanNodeStatsReport(
                        node_record_id=node_record_id,
                        rx_frames=counters.rx_frames,
                        tx_frames=counters.tx_frames,
                        frames_per_second=round(
                            len(counters.arrivals) / self._rate_window_seconds, 1
                        ),
                        last_frame_at=counters.last_frame_at,
                    )
                )
        return reports
