"""PWM outputs with boot-off defaults.

Configured by ``PWM_OUTPUTS`` in ``config.py`` as a list of
``{"name": "...", "pin": "D9"}`` dictionaries. Duty is 0-100; 0 is off.
"""

import board
import pwmio


class PwmOutputs:
    def __init__(self, outputs):
        self._pins = []
        self._duties = []
        for entry in outputs or ():
            pin_name = entry.get("pin") if isinstance(entry, dict) else None
            if not pin_name:
                continue
            pin = getattr(board, pin_name)
            output = pwmio.PWMOut(pin, frequency=1000, duty_cycle=0)
            self._pins.append(output)
            self._duties.append(0)

    def __len__(self):
        return len(self._pins)

    def set_duty(self, index, duty):
        if index < 0 or index >= len(self._pins):
            return False
        duty = max(0, min(100, int(duty)))
        self._duties[index] = duty
        self._pins[index].duty_cycle = int(duty * 65535 / 100)
        return True

    def all_off(self):
        for index in range(len(self._pins)):
            self.set_duty(index, 0)

    def duties(self):
        return list(self._duties)
