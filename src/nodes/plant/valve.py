"""Water valve output with boot-closed default and max-on cap.

The valve closes at boot before any other hardware starts and closes again when
its deadline expires, so a lost farm link cannot leave water running. The
command carries a requested max-on time in seconds (one-byte bus field); the
node converts it to ms and clamps it to ``VALVE_MAX_ON_MS``.

When ``VALVE_ACTIVE_LOW`` or ``VALVE_RELAY_PIN`` is None the valve stays
disabled, commands are ignored, and ``flags()`` reports it.
"""

import board
import digitalio

import protocol
from config import (
    VALVE_ACTIVE_LOW,
    VALVE_DEFAULT_ON_MS,
    VALVE_MAX_ON_MS,
    VALVE_RELAY_PIN,
)


class Valve:
    def __init__(self):
        self.enabled = VALVE_ACTIVE_LOW is not None and VALVE_RELAY_PIN is not None
        self.is_open = False
        self.capped = False
        self._pin = None
        self._deadline = None

        if self.enabled:
            pin = VALVE_RELAY_PIN
            if isinstance(pin, str):
                pin = getattr(board, pin)
            output = digitalio.DigitalInOut(pin)
            # Inactive level: high for an active-low relay, low otherwise.
            output.switch_to_output(value=VALVE_ACTIVE_LOW)
            self._pin = output

        self.all_off()

    def _apply(self, on):
        if self._pin is None:
            return False
        self._pin.value = (not on) if VALVE_ACTIVE_LOW else on
        return True

    def set(self, on, now, max_ms=None):
        """Open or close the valve. Returns True when applied."""
        if not self.enabled:
            return False
        if on:
            requested = max_ms or VALVE_DEFAULT_ON_MS
            cap = min(requested, VALVE_MAX_ON_MS)
            if not self._apply(True):
                return False
            self.is_open = True
            self._deadline = now + cap
        else:
            if not self._apply(False):
                return False
            self.is_open = False
            self._deadline = None
        self.capped = False
        return True

    def all_off(self):
        """Close the valve and clear any deadline, regardless of enabled state."""
        self._apply(False)
        self.is_open = False
        self._deadline = None

    def update(self, now):
        """Close the valve when its deadline expires without farm traffic."""
        if self._deadline is None or now < self._deadline:
            return
        self._apply(False)
        self.is_open = False
        self._deadline = None
        self.capped = True

    def flags(self):
        value = 0
        if self.is_open:
            value |= protocol.PLANT_FLAG_VALVE_OPEN
        if self.capped:
            value |= protocol.PLANT_FLAG_VALVE_CAPPED
        if not self.enabled:
            value |= protocol.PLANT_FLAG_VALVE_DISABLED
        return value
