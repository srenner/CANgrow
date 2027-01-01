"""Fixed-window work-time statistics for node health diagnostics."""


class WorkWindow:
    """Accumulates main-loop work time and reports min/avg/max each window."""

    def __init__(self, interval_ms):
        self.interval_ms = int(interval_ms)
        self._deadline = None
        self._min_ms = 0
        self._max_ms = 0
        self._sum_ms = 0
        self._count = 0

    def record(self, now_ms, work_ms):
        if work_ms < 0:
            work_ms = 0
        if self._deadline is None:
            self._deadline = now_ms + self.interval_ms
        if self._count == 0 or work_ms < self._min_ms:
            self._min_ms = work_ms
        if self._count == 0 or work_ms > self._max_ms:
            self._max_ms = work_ms
        self._sum_ms += work_ms
        self._count += 1
        if now_ms < self._deadline:
            return None

        avg_ms = self._sum_ms // self._count
        report = (self._min_ms, avg_ms, self._max_ms)
        self._deadline = now_ms + self.interval_ms
        self._min_ms = 0
        self._max_ms = 0
        self._sum_ms = 0
        self._count = 0
        return report
