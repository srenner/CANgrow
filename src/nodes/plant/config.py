"""Plant node configuration.

Valve and flow-meter pins are placeholders until the hardware review. Leaving a
pin as None disables that input/output; leaving VALVE_ACTIVE_LOW as None
disables the valve, so firmware can be flashed before the wiring is decided.
"""

NODE_TYPE = "plant"
NODE_TYPE_CODE = 0x02
NODE_ID = 0  # bench override; 0 = ask the farm for an assignment

CAN_BITRATE = 500_000
CAN_CRYSTAL_HZ = 16_000_000

VALVE_ACTIVE_LOW = None  # TODO before hardware connection
VALVE_RELAY_PIN = None
FLOW_METER_PIN = None

SOIL_SENSOR_ADDRESS = 0x36
PULSES_PER_LITER = 450.0  # Adafruit 828 (1/2" flow meter)

READ_INTERVAL_MS = 250
REPORT_INTERVAL_MS = 500
SOIL_TEMPERATURE_SMOOTHING = 0.125  # weight of each new reading (1/8)
SOIL_MOISTURE_SMOOTHING = 0.125  # weight of each new reading (1/8)
HEARTBEAT_INTERVAL_MS = 5_000
HEALTH_REPORT_INTERVAL_MS = 5_000
FLOW_SAMPLE_MS = 1_000
HELLO_TX_JITTER_MS = 250
ASSIGN_TIMEOUT_MS = 500
HELLO_RETRY_MIN_MS = 500
HELLO_RETRY_MAX_MS = 30_000
LOOP_MAX_SLEEP_MS = 50  # sleep shrinks by the work time
LOOP_MIN_SLEEP_MS = 1  # always yield at least this long
SENSOR_FAIL_LIMIT = 3

VALVE_MAX_ON_MS = 120_000  # hard cap; CAN arg is seconds, one byte
VALVE_DEFAULT_ON_MS = 30_000  # used when VALVE_ON carries arg 0
FLOW_STALL_MS = 3_000  # valve open this long with no pulses -> flow_stalled
PWM_OUTPUTS = []  # list of {"name": str, "pin": str}
