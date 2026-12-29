"""Environment node configuration.

Relay pins and polarity are placeholders until the hardware review. Leaving a
pin as None disables that output; leaving RELAY_ACTIVE_LOW as None disables the
whole relay bank, so firmware can be flashed before the wiring is decided.
"""

NODE_TYPE = "env"
NODE_TYPE_CODE = 0x01
NODE_ID = 0  # bench override; 0 = ask the farm for an assignment
PROTOCOL_VERSION = 1
FW_VERSION = 1
REQUIRE_ACK_FOR_COMMANDS = False  # reserved; commands work with any node ID

CAN_BITRATE = 500_000
CAN_CRYSTAL_HZ = 16_000_000

RELAY_ACTIVE_LOW = None  # TODO before hardware connection
LIGHT_RELAY_PIN = None
HEAT_RELAY_PIN = None
HUMIDITY_RELAY_PIN = None

BME688_ADDRESS = 0x77

READ_INTERVAL_MS = 500
REPORT_INTERVAL_MS = 500
HEARTBEAT_INTERVAL_MS = 5_000
HELLO_TX_JITTER_MS = 250
ASSIGN_TIMEOUT_MS = 500
HELLO_RETRY_MIN_MS = 500
HELLO_RETRY_MAX_MS = 30_000
LOOP_SLEEP_MS = 50
SENSOR_FAIL_LIMIT = 3

LIGHT_MAX_ON_MS = 72_000_000
HEAT_MAX_ON_MS = 1_800_000
HUMIDITY_MAX_ON_MS = 1_800_000
