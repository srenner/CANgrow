"""Environment node configuration.

Leaving a pin as None disables that output; leaving RELAY_ACTIVE_LOW as None
disables the whole relay bank.

Relay pins are board pin names (resolved in relays.py) so this module stays
host-importable. Light and heat use the right-header block D5, D6, D9-D12;
D9-D12 stay free for the planned humidity, AC, dehumidifier, and blower outputs.
"""

NODE_TYPE = "env"
NODE_TYPE_CODE = 0x01
NODE_ID = 0  # bench override; 0 = ask the farm for an assignment
REQUIRE_ACK_FOR_COMMANDS = False  # reserved; commands work with any node ID

CAN_BITRATE = 500_000
CAN_CRYSTAL_HZ = 16_000_000

RELAY_ACTIVE_LOW = False  # active-high relay inputs
LIGHT_RELAY_PIN = "D5"  # GPIO5
HEAT_RELAY_PIN = "D6"  # GPIO6
HUMIDITY_RELAY_PIN = None  # reserved D9; D10-D12 reserved for AC/dehumidifier/blower

BME688_ADDRESS = 0x77

READ_INTERVAL_MS = 500
REPORT_INTERVAL_MS = 500
HEARTBEAT_INTERVAL_MS = 5_000
HEALTH_REPORT_INTERVAL_MS = 5_000
HELLO_TX_JITTER_MS = 250
ASSIGN_TIMEOUT_MS = 500
HELLO_RETRY_MIN_MS = 500
HELLO_RETRY_MAX_MS = 30_000
LOOP_MAX_SLEEP_MS = 50  # sleep shrinks by the work time
LOOP_MIN_SLEEP_MS = 1  # always yield at least this long
SENSOR_FAIL_LIMIT = 3
PWM_OUTPUTS = []  # list of {"name": str, "pin": str}
