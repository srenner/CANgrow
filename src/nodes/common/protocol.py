"""CAN frame encoding for CANgrow nodes.

Pure ``struct`` helpers: no hardware imports, so this module can be imported
and tested on a host. All payloads are exactly 8 bytes and little-endian.

29-bit ID layout::

    bits 28..26  priority   (3)  0 = highest
    bits 25..22  class      (4)
    bits 21..6   node ID    (16)
    bits 5..0    subtype    (6)

Discovery frames put the 16-bit token hash in the node field. Everything else
puts the assigned node ID there.

Node-specific command codes and telemetry layouts share this module so both
firmware images stay aligned with one wire definition. Telemetry flags are
node-type specific: the same bit means different things in an environment frame
and a plant frame, so decode them against the sender's node type.
"""

import struct

NODE_TYPE_ENV = 0x01
NODE_TYPE_PLANT = 0x02

PRIORITY_EMERGENCY = 0
PRIORITY_COMMAND = 1
PRIORITY_DISCOVERY = 2
PRIORITY_CONFIG = 3
PRIORITY_TELEMETRY = 4

CLASS_DISCOVERY = 0x0
CLASS_COMMAND = 0x1
CLASS_TELEMETRY = 0x2
CLASS_CONFIG = 0x3

SUBTYPE_HELLO = 0x01
SUBTYPE_ASSIGN = 0x02
SUBTYPE_ASSIGN_ACK = 0x03
SUBTYPE_HEARTBEAT = 0x04

SUBTYPE_TELEMETRY = 0x01
SUBTYPE_PWM_TELEMETRY = 0x02
SUBTYPE_VERSION = 0x01
SUBTYPE_TIME = 0x02
SUBTYPE_DIAG = 0x03
DIAG_FLAG_SATURATED = 1 << 0

STATUS_OK = 0x00
STATUS_UNKNOWN_NODE = 0x01
STATUS_ID_CONFLICT = 0x02
STATUS_REJECTED = 0x03
STATUS_REASSIGN = 0x04
STATUS_REVOKE = 0x05

# Shared commands.
CMD_ALL_OFF = 0x07
CMD_IDENTIFY = 0x08
CMD_FACTORY_RESET = 0x09
CMD_FACTORY_RESET_NEW_TOKEN = 0x0A
CMD_SET_HEARTBEAT = 0x0B
CMD_REQUEST_STATE = 0x0C

# Environment commands.
CMD_LIGHT_ON = 0x01
CMD_LIGHT_OFF = 0x02
CMD_HEAT_ON = 0x03
CMD_HEAT_OFF = 0x04
CMD_HUMIDITY_ON = 0x05
CMD_HUMIDITY_OFF = 0x06

# Plant commands live in their own range so a stray environment command can
# never open a water valve.
CMD_VALVE_ON = 0x20
CMD_VALVE_OFF = 0x21

# Shared output command (valid on both node types).
CMD_PWM_SET = 0x30

# Environment telemetry flags.
FLAG_LIGHT_ON = 1 << 0
FLAG_HEAT_ON = 1 << 1
FLAG_HUMIDITY_ON = 1 << 2
FLAG_SENSOR_FAULT = 1 << 3
FLAG_REGISTERED = 1 << 4
FLAG_RELAYS_DISABLED = 1 << 6

# Plant telemetry flags.
PLANT_FLAG_VALVE_OPEN = 1 << 0
PLANT_FLAG_SENSOR_FAULT = 1 << 1
PLANT_FLAG_REGISTERED = 1 << 2
PLANT_FLAG_VALVE_CAPPED = 1 << 3
PLANT_FLAG_VALVE_DISABLED = 1 << 4
PLANT_FLAG_FLOW_STALLED = 1 << 5
PLANT_FLAG_FLOW_DISABLED = 1 << 6
PLANT_FLAG_FLOW_ACTIVE = 1 << 7

PAYLOAD_SIZE = 8
TOKEN_SIZE = 5
MIN_HEARTBEAT_INTERVAL_MS = 100
MAX_HEARTBEAT_INTERVAL_MS = 0xFFFFFFFF


def build_id(priority, frame_class, node_id, subtype):
    """Pack the four ID fields into a 29-bit extended CAN ID."""
    return (
        ((priority & 0x7) << 26)
        | ((frame_class & 0xF) << 22)
        | ((node_id & 0xFFFF) << 6)
        | (subtype & 0x3F)
    )


def parse_id(can_id):
    """Split a 29-bit extended CAN ID into (priority, class, node, subtype)."""
    if can_id < 0 or can_id > 0x1FFFFFFF:
        return None
    return (
        (can_id >> 26) & 0x7,
        (can_id >> 22) & 0xF,
        (can_id >> 6) & 0xFFFF,
        can_id & 0x3F,
    )


def token_hash(token):
    """Return the 16-bit FNV-1a hash used to route discovery frames.

    The 32-bit FNV-1a value is folded to 16 bits by XOR-ing its halves. A zero
    result maps to 1 so the node field is never mistaken for "unassigned".
    """
    if len(token) != TOKEN_SIZE:
        raise ValueError("token must be 5 bytes")
    value = 0x811C9DC5
    for byte in token:
        value ^= byte
        value = (value * 0x01000193) & 0xFFFFFFFF
    value = (value ^ (value >> 16)) & 0xFFFF
    return value if value else 1


def _payload(data):
    if data is None or len(data) != PAYLOAD_SIZE:
        return None
    return bytes(data)


def encode_hello(token, node_type, protocol_version):
    """Discovery HELLO: token(5), node_type(1), reserved(1), protocol(1)."""
    return struct.pack("<5sBBB", token, node_type, 0, protocol_version)


def decode_hello(data):
    data = _payload(data)
    if data is None:
        return None
    token, node_type, _reserved, protocol_version = struct.unpack("<5sBBB", data)
    return token, node_type, protocol_version


def encode_assign(token, status, assigned_id):
    """Farm ASSIGN: token(5), status(1), assigned_node_id(uint16)."""
    return struct.pack("<5sBH", token, status, assigned_id)


def decode_assign(data):
    data = _payload(data)
    if data is None:
        return None
    token, status, assigned_id = struct.unpack("<5sBH", data)
    return token, status, assigned_id


def encode_assign_ack(token, assigned_id, status):
    """Node ASSIGN_ACK: token(5), assigned_node_id(uint16), status(1)."""
    return struct.pack("<5sHB", token, assigned_id, status)


def decode_assign_ack(data):
    data = _payload(data)
    if data is None:
        return None
    token, assigned_id, status = struct.unpack("<5sHB", data)
    return token, assigned_id, status


def encode_heartbeat(token):
    """Node HEARTBEAT: token(5), reserved(3).

    The assigned node ID travels in the CAN ID's node field.
    """
    return struct.pack("<5s3s", token, b"\x00\x00\x00")


def decode_heartbeat(data):
    data = _payload(data)
    if data is None:
        return None
    return data[:TOKEN_SIZE]


def encode_version(build_seq, protocol_version):
    """Node VERSION: protocol_version(1), build_seq(uint32), reserved(3)."""
    return struct.pack("<BI3s", protocol_version, build_seq, b"\x00\x00\x00")


def decode_version(data):
    data = _payload(data)
    if data is None:
        return None
    protocol_version, build_seq, _reserved = struct.unpack("<BI3s", data)
    return build_seq, protocol_version


def encode_time(epoch_ms):
    """Farm TIME broadcast: epoch milliseconds, UTC (uint64)."""
    return struct.pack("<Q", epoch_ms & 0xFFFFFFFFFFFFFFFF)


def decode_time(data):
    data = _payload(data)
    if data is None:
        return None
    (epoch_ms,) = struct.unpack("<Q", data)
    return epoch_ms


def encode_diag(uptime_ms, min_ms, avg_ms, max_ms, flags=0):
    """Node DIAG: uptime_ms(uint32), min/avg/max work ms(uint8), flags(uint8).

    Work values clamp at 255 ms and set DIAG_FLAG_SATURATED when clipped.
    """
    saturated = min_ms > 255 or avg_ms > 255 or max_ms > 255
    if saturated:
        flags |= DIAG_FLAG_SATURATED
    return struct.pack(
        "<IBBBB",
        uptime_ms & 0xFFFFFFFF,
        max(0, min(255, min_ms)),
        max(0, min(255, avg_ms)),
        max(0, min(255, max_ms)),
        flags & 0xFF,
    )


def decode_diag(data):
    data = _payload(data)
    if data is None:
        return None
    return struct.unpack("<IBBBB", data)


def encode_pwm_set(index, duty, seq):
    """Farm PWM_SET: index(1), duty(1), seq(1), reserved(5)."""
    return struct.pack("<BBB5s", index & 0xFF, duty & 0xFF, seq & 0xFF, b"\x00" * 5)


def decode_pwm_set(data):
    data = _payload(data)
    if data is None:
        return None
    index, duty, seq, _reserved = struct.unpack("<BBB5s", data)
    return index, duty, seq


def encode_pwm_telemetry(index, duty, seq):
    """Node PWM telemetry: index(1), duty(1), reserved(2), seq(1), reserved(3)."""
    return struct.pack("<BB2sB3s", index & 0xFF, duty & 0xFF, b"\x00\x00", seq & 0xFF, b"\x00" * 3)


def decode_pwm_telemetry(data):
    data = _payload(data)
    if data is None:
        return None
    index, duty, _reserved, seq, _reserved2 = struct.unpack("<BB2sB3s", data)
    return index, duty, seq


def encode_command(arg, seq):
    """Farm command: arg(1), seq(1), reserved(6)."""
    return struct.pack("<BB6s", arg & 0xFF, seq & 0xFF, b"\x00" * 6)


def decode_command(data):
    data = _payload(data)
    if data is None:
        return None
    arg, seq, _reserved = struct.unpack("<BB6s", data)
    return arg, seq


def encode_heartbeat_interval(interval_ms, seq):
    """Farm SET_HEARTBEAT: arg(1)=0, seq(1), interval_ms(uint32), reserved(2)."""
    return struct.pack(
        "<BBI2s",
        0,
        seq & 0xFF,
        interval_ms & 0xFFFFFFFF,
        b"\x00\x00",
    )


def decode_heartbeat_interval(data):
    data = _payload(data)
    if data is None:
        return None
    _arg, seq, interval_ms, _reserved = struct.unpack("<BBI2s", data)
    return interval_ms, seq


def encode_telemetry(temperature_centi, humidity_centi, gas_kohm, flags, seq):
    """Environment telemetry: temp int16, hum uint16, gas uint16, flags, seq.

    ``temperature_centi`` is 0.01 degC, humidity is 0.01 %, gas is kOhm.
    """
    return struct.pack(
        "<hHHBB",
        temperature_centi,
        humidity_centi,
        gas_kohm,
        flags & 0xFF,
        seq & 0xFF,
    )


def decode_telemetry(data):
    data = _payload(data)
    if data is None:
        return None
    return struct.unpack("<hHHBB", data)


def encode_plant_telemetry(
    soil_temperature_centi, soil_moisture_raw, flow_ml_per_min, flags, seq
):
    """Plant telemetry: soil temp int16, moisture uint16, flow uint16, flags, seq.

    ``soil_temperature_centi`` is 0.01 degC. ``soil_moisture_raw`` is the
    uncalibrated capacitive reading (about 200 dry to 2000 wet).
    ``flow_ml_per_min`` is millilitres per minute.
    """
    return struct.pack(
        "<hHHBB",
        soil_temperature_centi,
        soil_moisture_raw,
        flow_ml_per_min,
        flags & 0xFF,
        seq & 0xFF,
    )


def decode_plant_telemetry(data):
    data = _payload(data)
    if data is None:
        return None
    return struct.unpack("<hHHBB", data)
