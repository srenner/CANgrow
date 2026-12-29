"""MCP2515 transport for the Adafruit RP2040 CAN Feather.

The Feather exposes CAN_CS, CAN_RESET, and CAN_STANDBY. Standby is driven low
for normal operation, reset is pulsed before the library initializes the
controller, and frames are software-filtered by the node state machine.

``send()`` raises on a full FIFO or bus error in the library, so failures are
counted and the frame is dropped. A bus-off condition restarts the controller at
most once per second.

Bitrate and crystal frequency are constructor arguments so this module can be
shared without importing a node's ``config``.
"""

import time

import board
import digitalio
from adafruit_mcp2515 import MCP2515
from adafruit_mcp2515.canio import BusState, Message, RemoteTransmissionRequest

RESET_PULSE_MS = 10
BUS_OFF_RESTART_MS = 1_000


class CanLink:
    def __init__(self, bitrate=500_000, crystal_hz=16_000_000):
        self.bitrate = bitrate
        self.crystal_hz = crystal_hz
        self._can = None
        self._standby = None
        self._reset = None
        self._last_restart = 0.0
        self.tx_errors = 0
        self.bus_off_events = 0

    def setup(self):
        self._standby = digitalio.DigitalInOut(board.CAN_STANDBY)
        self._standby.switch_to_output(value=False)

        self._reset = digitalio.DigitalInOut(board.CAN_RESET)
        self._reset.switch_to_output(value=True)
        self._reset.value = False
        time.sleep(RESET_PULSE_MS / 1000)
        self._reset.value = True
        time.sleep(RESET_PULSE_MS / 1000)

        cs = digitalio.DigitalInOut(board.CAN_CS)
        cs.switch_to_output(value=True)

        self._can = MCP2515(
            board.SPI(),
            cs,
            baudrate=self.bitrate,
            crystal_freq=self.crystal_hz,
        )
        return self

    def send(self, can_id, data):
        if self._can is None:
            return False
        try:
            self._can.send(Message(id=can_id, data=bytes(data), extended=True))
            return True
        except (RuntimeError, OSError):
            self.tx_errors += 1
            return False

    def poll(self, max_frames=16):
        frames = []
        if self._can is None:
            return frames

        self._check_bus_state()
        for _ in range(max_frames):
            try:
                frame = self._can.read_message()
            except (RuntimeError, OSError):
                break
            if frame is None:
                break
            if isinstance(frame, RemoteTransmissionRequest):
                continue
            frames.append((frame.id, bytes(frame.data)))
        return frames

    def _check_bus_state(self):
        try:
            state = self._can.state
        except (RuntimeError, OSError):
            return
        if state != BusState.BUS_OFF:
            return
        now = time.monotonic() * 1000
        if now - self._last_restart < BUS_OFF_RESTART_MS:
            return
        self._last_restart = now
        self.bus_off_events += 1
        try:
            self._can.restart()
        except (RuntimeError, OSError):
            pass
