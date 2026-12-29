"""Plant node configuration.

Valve and flow-meter pins are placeholders until the hardware review. Leaving a
pin as None disables that input/output; leaving VALVE_ACTIVE_LOW as None
disables the valve, so firmware can be flashed before the wiring is decided.
"""

NODE_TYPE = "plant"
NODE_TYPE_CODE = 0x02
NODE_ID = 0  # bench override; 0 = ask the farm for an assignment
PROTOCOL_VERSION = 1
FW_VERSION = 1

CAN_BITRATE = 500_000
CAN_CRYSTAL_HZ = 16_000_000

VALVE_ACTIVE_LOW = None  # TODO before hardware connection
VALVE_RELAY_PIN = None
FLOW_METER_PIN = None

SOIL_SENSOR_ADDRESS = 0x36
PULSES_PER_LITER = 450.0  # Adafruit 828 (1/2" flow meter)

READ_INTERVAL_MS = 500
REPORT_INTERVAL_MS = 500
HEARTBEAT_INTERVAL_S = 30
FLOW_SAMPLE_S = 1.0
HELLO_TX_JITTER_MS = 250
ASSIGN_TIMEOUT_MS = 500
HELLO_RETRY_MIN_S = 0.5
HELLO_RETRY_MAX_S = 30
LOOP_SLEEP_S = 0.05
SENSOR_FAIL_LIMIT = 3

VALVE_MAX_ON_S = 120  # hard cap; the CAN arg is one byte anyway
VALVE_DEFAULT_ON_S = 30  # used when VALVE_ON carries arg 0
FLOW_STALL_S = 3.0  # valve open this long with no pulses -> close
