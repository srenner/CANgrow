"""Pulse flow meter adapter.

The Adafruit 828 flow meter outputs a pulse train proportional to flow (about
450 pulses per litre). RP2040 ``countio.Counter`` counts rising edges in
hardware, so the main loop only samples at ``FLOW_SAMPLE_MS`` and derives a rate
from the difference.

When ``FLOW_METER_PIN`` is None the meter is disabled, ``enabled`` is False,
and the rate stays zero.
"""

import time

import board
import countio
import digitalio

from config import FLOW_METER_PIN, FLOW_SAMPLE_MS, PULSES_PER_LITER


class FlowMeter:
    def __init__(self):
        self.enabled = FLOW_METER_PIN is not None
        self._counter = None
        self._last_count = 0
        self._last_time = time.monotonic() * 1000
        self.pulses = 0
        self.rate_ml_per_min = 0.0

        if self.enabled:
            try:
                pin = FLOW_METER_PIN
                if isinstance(pin, str):
                    pin = getattr(board, pin)
                self._counter = countio.Counter(
                    pin, edge=countio.Edge.RISE, pull=digitalio.Pull.UP
                )
            except (RuntimeError, OSError, ValueError, TypeError) as error:
                self._counter = None
                self.enabled = False
                print("flow meter init failed:", error)

    def update(self, now):
        """Sample the pulse counter and refresh the flow rate."""
        if self._counter is None:
            return
        if now - self._last_time < FLOW_SAMPLE_MS:
            return

        count = self._counter.count
        delta = count - self._last_count
        elapsed = now - self._last_time
        if elapsed <= 0:
            return

        self._last_count = count
        self._last_time = now
        self.pulses = count
        if delta <= 0:
            self.rate_ml_per_min = 0.0
        else:
            self.rate_ml_per_min = (delta / PULSES_PER_LITER) * (60_000_000.0 / elapsed)
