"""Environment node entry point.

CircuitPython runs this file as ``CIRCUITPY/code.py`` on boot; the other modules
in this directory plus ``src/nodes/common/`` sit flat next to it (see README.md).

Relay outputs are configured before any other hardware so a reset cannot leave
an actuator energized. If the relay polarity is still unset, the bank stays
inert and commands are ignored.
"""

import time

import board
import digitalio

from can_link import CanLink
from config import (
    CAN_BITRATE,
    CAN_CRYSTAL_HZ,
    HEALTH_REPORT_INTERVAL_MS,
    LOOP_SLEEP_MS,
    NODE_TYPE_CODE,
    PWM_OUTPUTS,
)
from health import WorkWindow
from identity import load_identity
from node import Node
from pwm_output import PwmOutputs
from relays import RelayBank
from sensors import BME688Sensor

IDENTITY_PREFIX = "cangrow-env-"


def main():
    relay_bank = RelayBank()
    pwm_outputs = PwmOutputs(PWM_OUTPUTS)

    led = digitalio.DigitalInOut(board.LED)
    led.switch_to_output(value=False)

    identity = load_identity(NODE_TYPE_CODE, IDENTITY_PREFIX)
    print("identity:", identity.name)
    if not identity.persistent:
        print("warning: no usable NVM, identity will change on reboot")

    sensor = None
    try:
        sensor = BME688Sensor(board.STEMMA_I2C())
    except (RuntimeError, OSError, ValueError) as error:
        print("sensor init failed:", error)

    link = CanLink(CAN_BITRATE, CAN_CRYSTAL_HZ)
    try:
        link.setup()
    except (RuntimeError, OSError, ValueError) as error:
        print("CAN init failed:", error)

    node = Node(identity, link, sensor, relay_bank, led=led, pwm_outputs=pwm_outputs)
    print("node id:", node.node_id, "provisioned:", node.provisioned)
    work_window = WorkWindow(HEALTH_REPORT_INTERVAL_MS)

    while True:
        now = int(time.monotonic() * 1000)
        started = time.monotonic()
        try:
            node.update(now)
        except Exception as error:  # keep the loop alive; report and continue
            print("loop error:", error)
        work_ms = int((time.monotonic() - started) * 1000)
        report = work_window.record(now, work_ms)
        if report is not None:
            try:
                node.send_health(now, report[0], report[1], report[2])
            except Exception as error:
                print("health error:", error)
        time.sleep(LOOP_SLEEP_MS / 1000)


main()
