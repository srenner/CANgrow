"""Relay outputs with boot-off defaults and farm-owned state.

Relays stay in the state the farm last commanded until the farm sends an update
or the node turns everything off on a sensor fault.

When ``RELAY_ACTIVE_LOW`` is None the whole bank stays disabled and commands are
ignored. A pin that is None disables only that output. Disabled outputs always
read as off.
"""

import board
import digitalio

import protocol
from config import (
    HEAT_RELAY_PIN,
    HUMIDITY_RELAY_PIN,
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

        self._pins = [None, None, None]
        self._states = [False, False, False]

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

    def _set(self, output, on):
        if not self.enabled:
            return False
        if not self._apply(output, on):
            return False
        self._states[output] = on
        self._sync_flags()
        return True

    def set_light(self, on):
        return self._set(LIGHT, on)

    def set_heat(self, on):
        return self._set(HEAT, on)

    def set_humidity(self, on):
        return self._set(HUMIDITY, on)

    def set_state(self, mask):
        self.set_light(bool(mask & protocol.FLAG_LIGHT_ON))
        self.set_heat(bool(mask & protocol.FLAG_HEAT_ON))
        self.set_humidity(bool(mask & protocol.FLAG_HUMIDITY_ON))

    def all_off(self):
        for output in (LIGHT, HEAT, HUMIDITY):
            if self._pins[output] is not None:
                self._apply(output, False)
            self._states[output] = False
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
        if self.any_output_disabled:
            value |= protocol.FLAG_RELAYS_DISABLED
        return value
