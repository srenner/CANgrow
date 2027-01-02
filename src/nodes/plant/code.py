"""Plant node entry point.

CircuitPython runs this file as ``CIRCUITPY/code.py`` on boot; the other modules
in this directory plus ``src/nodes/common/`` sit flat next to it (see README.md).

The valve is driven closed before any other hardware so a reset cannot leave
water running. If the valve polarity or pin is still unset, the valve stays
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
    LOOP_MAX_SLEEP_MS,
    LOOP_MIN_SLEEP_MS,
    NODE_TYPE,
    NODE_TYPE_CODE,
    PWM_OUTPUTS,
)
from flow import FlowMeter
from health import HealthWindow
from identity import load_identity
from node import Node
from pwm_output import PwmOutputs
from sensors import SoilSensor
from valve import Valve

IDENTITY_PREFIX = "cangrow-plant-"


def main():
    valve = Valve()
    pwm_outputs = PwmOutputs(PWM_OUTPUTS)

    led = digitalio.DigitalInOut(board.LED)
    led.switch_to_output(value=False)

    identity = load_identity(NODE_TYPE_CODE, IDENTITY_PREFIX)
    print("identity:", identity.name)
    if not identity.persistent:
        print("warning: no usable NVM, identity will change on reboot")

    sensor = None
    try:
        sensor = SoilSensor(board.STEMMA_I2C())
    except (RuntimeError, OSError, ValueError):
        print("soil sensor init failed")

    flow = FlowMeter()

    link = CanLink(bitrate=CAN_BITRATE, crystal_hz=CAN_CRYSTAL_HZ)
    try:
        link.setup()
    except (RuntimeError, OSError, ValueError) as error:
        print("CAN init failed:", error)

    node = Node(
        identity, link, sensor, valve, flow, led=led, pwm_outputs=pwm_outputs
    )
    print("node type:", NODE_TYPE, "node id:", node.node_id, "provisioned:", node.provisioned)
    health_window = HealthWindow(HEALTH_REPORT_INTERVAL_MS)

    while True:
        now = int(time.monotonic() * 1000)
        started = time.monotonic()
        try:
            node.update(now)
        except Exception as error:  # keep the loop alive; report and continue
            print("loop error:", error)
        sleep_seconds = LOOP_MAX_SLEEP_MS / 1000 - (time.monotonic() - started)
        min_sleep_seconds = LOOP_MIN_SLEEP_MS / 1000
        is_spike = sleep_seconds <= min_sleep_seconds
        if sleep_seconds < min_sleep_seconds:
            sleep_seconds = min_sleep_seconds
        report = health_window.record(now, is_spike)
        if report is not None:
            try:
                node.send_health(now, report[0], report[1])
            except Exception as error:
                print("health error:", error)
        time.sleep(sleep_seconds)


main()
