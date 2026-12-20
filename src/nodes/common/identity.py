"""Identity token and non-volatile record shared by CANgrow nodes.

The token is 5 random bytes rendered as eight Crockford base32 characters. The
assigned node ID is stored next to it in a two-slot record inside
``microcontroller.nvm``.

This module is node-type agnostic: ``load_identity()`` takes the node type code
and name prefix so an environment and a plant image can share it. A record is
only reused when its node-type byte matches, so reflashing a board with a
different firmware image generates a fresh token instead of inheriting the old
identity.

RP2040 caveat: CircuitPython implements an NVM write by erasing and rewriting a
whole flash sector, so both slots share one failure window. They protect against
a corrupt record, not against a power loss mid-write. If both slots fail
validation, the identity is regenerated and the node re-enters discovery.
"""

import os
import struct

RECORD_MAGIC = b"CGRW"
RECORD_VERSION = 1
SLOT_OFFSETS = (0, 64)
RECORD_SIZE = 18
NVM_MIN_SIZE = 128
TOKEN_SIZE = 5
BASE32_ALPHABET = "0123456789abcdefghjkmnpqrstvwxyz"


def crc8(data):
    """CRC-8, polynomial 0x07, initial value 0."""
    crc = 0
    for byte in data:
        crc ^= byte
        for _ in range(8):
            if crc & 0x80:
                crc = ((crc << 1) ^ 0x07) & 0xFF
            else:
                crc = (crc << 1) & 0xFF
    return crc


def token_to_string(token):
    """Render a 5-byte token as eight Crockford base32 characters."""
    if len(token) != TOKEN_SIZE:
        raise ValueError("token must be 5 bytes")
    value = 0
    for byte in token:
        value = (value << 8) | byte
    chars = []
    for shift in range(35, -1, -5):
        chars.append(BASE32_ALPHABET[(value >> shift) & 0x1F])
    return "".join(chars)


def _new_token():
    """Return 5 random bytes, falling back to folding the chip UID."""
    try:
        token = os.urandom(TOKEN_SIZE)
        if len(token) == TOKEN_SIZE:
            return bytes(token)
    except (AttributeError, NotImplementedError):
        pass

    uid = b"\x01\x02\x03\x04\x05\x06\x07\x08"
    try:
        import microcontroller

        uid = bytes(microcontroller.cpu.uid)
    except (ImportError, AttributeError):
        pass

    token = bytearray(TOKEN_SIZE)
    for index, byte in enumerate(uid):
        token[index % TOKEN_SIZE] ^= byte
    return bytes(token)


def _encode_record(node_type, token, assigned_id, seq):
    body = struct.pack(
        "<4sBB5sHI", RECORD_MAGIC, RECORD_VERSION, node_type, token, assigned_id, seq
    )
    return body + bytes((crc8(body),))


def _decode_record(raw):
    if raw is None or len(raw) != RECORD_SIZE:
        return None
    if raw[:4] != RECORD_MAGIC or raw[4] != RECORD_VERSION:
        return None
    if crc8(raw[:-1]) != raw[-1]:
        return None
    _magic, _version, node_type, token, assigned_id, seq = struct.unpack(
        "<4sBB5sHI", raw[:-1]
    )
    if len(token) != TOKEN_SIZE or assigned_id > 0xFFFF:
        return None
    return node_type, token, assigned_id, seq


class Identity:
    """Token plus assigned node ID, with optional persistence."""

    def __init__(self, token, assigned_id=0, seq=0, node_type=0, name_prefix=""):
        self.token = bytes(token)
        self.assigned_id = assigned_id
        self.seq = seq
        self.node_type = node_type
        self.name_prefix = name_prefix
        self.last_slot = None
        self.nvm = None

    @property
    def token_string(self):
        return token_to_string(self.token)

    @property
    def name(self):
        return self.name_prefix + self.token_string

    @property
    def persistent(self):
        return self.nvm is not None

    def attach_nvm(self, nvm):
        self.nvm = nvm

    def save(self, assigned_id):
        """Persist the identity. Returns True when it reached NVM.

        Without NVM the change stays in memory only and False is returned.
        The inactive slot is written and read back before it is trusted.
        """
        previous_id = self.assigned_id
        self.assigned_id = assigned_id

        if self.nvm is None:
            self.seq += 1
            return False

        next_seq = self.seq + 1
        slot = 1 if self.last_slot == 0 else 0
        offset = SLOT_OFFSETS[slot]
        record = _encode_record(self.node_type, self.token, assigned_id, next_seq)

        try:
            self.nvm[offset : offset + RECORD_SIZE] = record
            stored = self.nvm[offset : offset + RECORD_SIZE]
        except (AttributeError, OSError, ValueError):
            self.assigned_id = previous_id
            return False

        expected = (self.node_type, self.token, assigned_id, next_seq)
        if _decode_record(stored) != expected:
            self.assigned_id = previous_id
            return False

        self.seq = next_seq
        self.last_slot = slot
        return True

    def regenerate(self):
        """Replace the token and clear the assignment."""
        self.token = _new_token()
        self.save(0)


def load_identity(node_type, name_prefix):
    """Load the newest valid record for this node type, or create a new one."""
    nvm = None
    try:
        import microcontroller

        nvm = microcontroller.nvm
    except (ImportError, AttributeError):
        nvm = None

    usable = nvm is not None and len(nvm) >= NVM_MIN_SIZE
    identity = None

    if usable:
        for slot, offset in enumerate(SLOT_OFFSETS):
            decoded = _decode_record(nvm[offset : offset + RECORD_SIZE])
            if decoded is None:
                continue
            record_type, token, assigned_id, seq = decoded
            if record_type != node_type:
                # A record from another firmware image is not ours to reuse.
                continue
            if identity is None or seq > identity.seq:
                identity = Identity(
                    token, assigned_id, seq, node_type, name_prefix
                )
                identity.last_slot = slot

    if identity is None:
        identity = Identity(_new_token(), 0, 0, node_type, name_prefix)
        if usable:
            identity.attach_nvm(nvm)
            identity.save(0)
        return identity

    identity.attach_nvm(nvm)
    return identity
