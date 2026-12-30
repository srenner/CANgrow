"""Relay outputs with boot-off defaults and max-on caps.

Heat and humidity are capped at 30 minutes and lights at 20 hours, so a lost
farm link cannot leave an actuator on indefinitely. Caps expire in ``update()``
without needing a message from the farm.

When ``RELAY_ACTIVE_LOW`` is None the whole bank stays disabled and commands are
ignored. A pin that is None disables only that output. Disabled outputs always
read as off.
"""

import board
import digitalio

import protocol
from config import (
    HEAT_MAX_ON_MS,
    HEAT_RELAY_PIN,
    HUMIDITY_MAX_ON_MS,
    HUMIDITY_RELAY_PIN,
    LIGHT_MAX_ON_MS,
    LIGHT_RELAY_PIN,
    RELAY_ACTIVE_LOW,
)

LIGHT = 0
HEAT = 1
HUMIDITY = 2


class RelayBank:
    def __init__(self):
        self.enabled = RELAY_ACTIVE_LOW is not None
        self.any_output_disabled = not self.enabled
        self.light_on = False
        self.heat_on = False
        self.humidity_on = False
        self.capped = False

        self._pins = [None, None, None]
        self._states = [False, False, False]
        self._deadlines = [None, None, None]

        if self.enabled:
            self._pins[LIGHT] = self._make_pin(LIGHT_RELAY_PIN)
            self._pins[HEAT] = self._make_pin(HEAT_RELAY_PIN)
            self._pins[HUMIDITY] = self._make_pin(HUMIDITY_RELAY_PIN)

        self.all_off()

    def _make_pin(self, pin):
        if pin is None:
            self.any_output_disabled = True
            return None
        if isinstance(pin, str):
            pin = getattr(board, pin)
        output = digitalio.DigitalInOut(pin)
        output.switch_to_output(value=RELAY_ACTIVE_LOW)
        return output

    def _apply(self, output, on):
        pin = self._pins[output]
        if pin is None:
            return False
        pin.value = (not on) if RELAY_ACTIVE_LOW else on
        return True

    def _set(self, output, on, now, max_ms):
        if not self.enabled:
            return False
        if not self._apply(output, on):
            return False
        self._states[output] = on
        self._deadlines[output] = (now + max_ms) if on else None
        self.capped = False
        self._sync_flags()
        return True

    def set_light(self, on, now):
        return self._set(LIGHT, on, now, LIGHT_MAX_ON_MS)

    def set_heat(self, on, now, max_ms=None):
        cap = HEAT_MAX_ON_MS
        if max_ms:
            cap = min(max_ms, HEAT_MAX_ON_MS)
        return self._set(HEAT, on, now, cap)

    def set_humidity(self, on, now):
        return self._set(HUMIDITY, on, now, HUMIDITY_MAX_ON_MS)

    def all_off(self):
        for output in (LIGHT, HEAT, HUMIDITY):
            if self._pins[output] is not None:
                self._apply(output, False)
            self._states[output] = False
            self._deadlines[output] = None
        self._sync_flags()

    def update(self, now):
        for output in (LIGHT, HEAT, HUMIDITY):
            deadline = self._deadlines[output]
            if deadline is None or now < deadline:
                continue
            self._apply(output, False)
            self._states[output] = False
            self._deadlines[output] = None
            self.capped = True
        self._sync_flags()

    def _sync_flags(self):
        self.light_on = self._states[LIGHT]
        self.heat_on = self._states[HEAT]
        self.humidity_on = self._states[HUMIDITY]

    def flags(self, registered, sensor_fault):
        value = 0
        if self.light_on:
            value |= protocol.FLAG_LIGHT_ON
        if self.heat_on:
            value |= protocol.FLAG_HEAT_ON
        if self.humidity_on:
            value |= protocol.FLAG_HUMIDITY_ON
        if sensor_fault:
            value |= protocol.FLAG_SENSOR_FAULT
        if registered:
            value |= protocol.FLAG_REGISTERED
        if self.capped:
            value |= protocol.FLAG_ACTUATOR_CAPPED
        if self.any_output_disabled:
            value |= protocol.FLAG_RELAYS_DISABLED
        return value
