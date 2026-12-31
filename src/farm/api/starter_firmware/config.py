"""Generic starter firmware configuration.

Starter firmware drives no outputs. It only announces the board and token so
the farm wizard can build a node-specific installer.
"""

NODE_TYPE = "starter"
NODE_TYPE_CODE = 0x00
NODE_ID = 0  # bench override; 0 = ask the farm for an assignment

CAN_BITRATE = 500_000
CAN_CRYSTAL_HZ = 16_000_000

HEARTBEAT_INTERVAL_MS = 5_000
HELLO_TX_JITTER_MS = 250
ASSIGN_TIMEOUT_MS = 500
HELLO_RETRY_MIN_MS = 500
HELLO_RETRY_MAX_MS = 30_000
LOOP_SLEEP_MS = 50
