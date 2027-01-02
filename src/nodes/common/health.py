"""Loop-count and CPU-spike counters for node health diagnostics."""


class HealthWindow:
    """Counts loops and sleep-floor spike events per report window."""

    def __init__(self, interval_ms):
        self.interval_ms = int(interval_ms)
        self._deadline = None
        self._loops = 0
        self._spikes = 0

    def record(self, now_ms, is_spike):
        if self._deadline is None:
            self._deadline = now_ms + self.interval_ms
        self._loops += 1
        if is_spike:
            self._spikes += 1
        if now_ms < self._deadline:
            return None

        report = (self._loops, self._spikes)
        self._deadline = now_ms + self.interval_ms
        self._loops = 0
        self._spikes = 0
        return report
