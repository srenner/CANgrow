"""Generic starter node entry point.

CircuitPython runs this file as ``CIRCUITPY/code.py`` on boot. It reports the
board id and token to the farm; it never drives any output.
"""

import time

import board
import digitalio

from can_link import CanLink
from config import CAN_BITRATE, CAN_CRYSTAL_HZ, LOOP_SLEEP_MS, NODE_TYPE_CODE
from identity import load_identity
from node import Node

IDENTITY_PREFIX = "cangrow-node-"


def main():
    led = digitalio.DigitalInOut(board.LED)
    led.switch_to_output(value=False)

    identity = load_identity(NODE_TYPE_CODE, IDENTITY_PREFIX)
    print("identity:", identity.name)
    if not identity.persistent:
        print("warning: no usable NVM, identity will change on reboot")

    link = CanLink(CAN_BITRATE, CAN_CRYSTAL_HZ)
    try:
        link.setup()
    except (RuntimeError, OSError, ValueError) as error:
        print("CAN init failed:", error)

    node = Node(identity, link, board.board_id, led=led)
    print(
        "starter board:",
        node.board_id,
        "node id:",
        node.node_id,
        "provisioned:",
        node.provisioned,
    )

    while True:
        now = int(time.monotonic() * 1000)
        try:
            node.update(now)
        except Exception as error:  # keep the loop alive; report and continue
            print("loop error:", error)
        time.sleep(LOOP_SLEEP_MS / 1000)


main()
