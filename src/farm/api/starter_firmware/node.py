"""Starter node state machine: provisioning, board reporting, identify.

Starter firmware drives no outputs. It gets a normal assigned node Id through
the usual HELLO/ASSIGN handshake, reports ``board.board_id`` in chunked
discovery frames, and accepts the shared identify command.
"""

import random
import time

import protocol
from version import BUILD_SEQ, PROTOCOL_VERSION
from config import (
    ASSIGN_TIMEOUT_MS,
    HEARTBEAT_INTERVAL_MS,
    HELLO_RETRY_MAX_MS,
    HELLO_RETRY_MIN_MS,
    HELLO_TX_JITTER_MS,
    NODE_ID,
    NODE_TYPE_CODE,
)

IDENTIFY_MS = 2_000
LED_BLINK_MS = 500
LED_IDENTIFY_MS = 100
STARTER_CHUNK_SIZE = 6


class Node:
    def __init__(self, identity, link, board_id, led=None):
        self.identity = identity
        self.link = link
        self.board_id = str(board_id or "unknown")
        self.led = led

        self.provisioned = False
        self.override = False
        self.node_id = 0

        self.next_heartbeat = 0.0
        self.heartbeat_interval_ms = HEARTBEAT_INTERVAL_MS

        self.hello_sent = False
        self.assign_deadline = 0.0
        self.retry_at = 0.0
        self.backoff = HELLO_RETRY_MIN_MS

        self.identify_until = 0.0
        self.next_led_toggle = 0.0

        now = time.monotonic() * 1000
        if identity.assigned_id:
            self.node_id = identity.assigned_id
            self.provisioned = True
        elif NODE_ID:
            self.node_id = NODE_ID
            self.provisioned = True
            self.override = True
        else:
            self._enter_discovery(now)

    @property
    def name(self):
        return self.identity.name

    def _enter_discovery(self, now):
        self.hello_sent = False
        self.assign_deadline = 0.0
        self.backoff = HELLO_RETRY_MIN_MS
        self.retry_at = now + random.uniform(0, HELLO_TX_JITTER_MS)

    def update(self, now):
        self._poll_can(now)
        self._update_led(now)

        if self.provisioned:
            self._maybe_heartbeat(now)
        else:
            self._maybe_hello(now)

    def _poll_can(self, now):
        for can_id, data in self.link.poll():
            parsed = protocol.parse_id(can_id)
            if parsed is None:
                continue
            _priority, frame_class, node_id, subtype = parsed
            if frame_class == protocol.CLASS_DISCOVERY:
                self._handle_discovery(subtype, node_id, data, now)
            elif frame_class == protocol.CLASS_COMMAND:
                if self.provisioned and node_id == self.node_id:
                    self._handle_command(subtype, data, now)

    def _handle_discovery(self, subtype, node_id, data, now):
        if subtype == protocol.SUBTYPE_ASSIGN:
            decoded = protocol.decode_assign(data)
            if decoded is None:
                return
            token, status, assigned_id = decoded
            self._handle_assign(token, status, assigned_id, now)
            return

        if subtype == protocol.SUBTYPE_ASSIGN_ACK:
            decoded = protocol.decode_assign_ack(data)
            if decoded is None:
                return
            token, assigned_id, _status = decoded
            if (
                self.provisioned
                and node_id == self.node_id
                and assigned_id == self.node_id
                and token != self.identity.token
            ):
                self._handle_conflict(token, now)
        elif subtype == protocol.SUBTYPE_HEARTBEAT:
            token = protocol.decode_heartbeat(data)
            if token is None:
                return
            if (
                self.provisioned
                and node_id == self.node_id
                and token != self.identity.token
            ):
                self._handle_conflict(token, now)

    def _handle_assign(self, token, status, assigned_id, now):
        if token != self.identity.token:
            return

        if status == protocol.STATUS_REVOKE:
            if self.provisioned:
                self._revoke(now)
            return

        if status not in (protocol.STATUS_OK, protocol.STATUS_REASSIGN):
            return
        if assigned_id < 1:
            return

        if self.provisioned and not self.override and assigned_id == self.node_id:
            self._send_assign_ack(protocol.STATUS_OK)
            return

        stored = self.identity.save(assigned_id)
        if not stored and self.identity.persistent:
            self._send_assign_ack(protocol.STATUS_REJECTED)
            return

        self.node_id = assigned_id
        self.provisioned = True
        self.override = False
        self.next_heartbeat = now
        self._send_assign_ack(protocol.STATUS_OK)
        self._send_starter_info()

    def _handle_conflict(self, other_token, now):
        if self.identity.token > other_token:
            self._revoke(now)

    def _revoke(self, now):
        self.identity.save(0)
        self.provisioned = False
        self.override = False
        self.node_id = 0
        self._enter_discovery(now)

    def _handle_command(self, subtype, data, now):
        decoded = protocol.decode_command(data)
        if decoded is None:
            return
        _arg, _seq = decoded
        if subtype == protocol.CMD_IDENTIFY:
            self.identify_until = now + IDENTIFY_MS
        elif subtype == protocol.CMD_ALL_OFF:
            pass
        elif subtype == protocol.CMD_FACTORY_RESET:
            self._factory_reset(now, regenerate=False)
        elif subtype == protocol.CMD_FACTORY_RESET_NEW_TOKEN:
            self._factory_reset(now, regenerate=True)

    def _factory_reset(self, now, regenerate):
        if regenerate:
            self.identity.regenerate()
        else:
            self.identity.save(0)
        self.provisioned = False
        self.override = False
        self.node_id = 0
        self._enter_discovery(now)

    def _discovery_id(self):
        return protocol.token_hash(self.identity.token)

    def _send_hello(self):
        payload = protocol.encode_hello(
            self.identity.token, NODE_TYPE_CODE, PROTOCOL_VERSION
        )
        can_id = protocol.build_id(
            protocol.PRIORITY_DISCOVERY,
            protocol.CLASS_DISCOVERY,
            self._discovery_id(),
            protocol.SUBTYPE_HELLO,
        )
        self.link.send(can_id, payload)

    def _send_assign_ack(self, status):
        payload = protocol.encode_assign_ack(
            self.identity.token, self.node_id, status
        )
        can_id = protocol.build_id(
            protocol.PRIORITY_DISCOVERY,
            protocol.CLASS_DISCOVERY,
            self.node_id,
            protocol.SUBTYPE_ASSIGN_ACK,
        )
        self.link.send(can_id, payload)

    def _maybe_hello(self, now):
        if self.hello_sent:
            if now < self.assign_deadline:
                return
            self.hello_sent = False
            self.retry_at = now + self.backoff + random.uniform(
                0, HELLO_TX_JITTER_MS
            )
            self.backoff = min(self.backoff * 2, HELLO_RETRY_MAX_MS)
            return

        if now < self.retry_at:
            return
        self._send_hello()
        self.hello_sent = True
        self.assign_deadline = now + ASSIGN_TIMEOUT_MS

    def _maybe_heartbeat(self, now):
        if now < self.next_heartbeat:
            return
        self.next_heartbeat = now + self.heartbeat_interval_ms
        payload = protocol.encode_heartbeat(self.identity.token)
        can_id = protocol.build_id(
            protocol.PRIORITY_DISCOVERY,
            protocol.CLASS_DISCOVERY,
            self.node_id,
            protocol.SUBTYPE_HEARTBEAT,
        )
        self.link.send(can_id, payload)
        self._send_version()
        self._send_starter_info()

    def _send_version(self):
        payload = protocol.encode_version(BUILD_SEQ, PROTOCOL_VERSION)
        can_id = protocol.build_id(
            protocol.PRIORITY_CONFIG,
            protocol.CLASS_CONFIG,
            self.node_id,
            protocol.SUBTYPE_VERSION,
        )
        self.link.send(can_id, payload)

    def _send_starter_info(self):
        data = self.board_id.encode("ascii", "replace")
        if not data:
            data = b"unknown"
        chunks = [
            data[index : index + STARTER_CHUNK_SIZE]
            for index in range(0, len(data), STARTER_CHUNK_SIZE)
        ]
        total = len(chunks)
        for index, chunk in enumerate(chunks):
            payload = protocol.encode_starter_info(index, total, chunk)
            can_id = protocol.build_id(
                protocol.PRIORITY_DISCOVERY,
                protocol.CLASS_DISCOVERY,
                self.node_id,
                protocol.SUBTYPE_STARTER_INFO,
            )
            self.link.send(can_id, payload)

    def _update_led(self, now):
        if self.led is None:
            return

        if now < self.identify_until:
            if now >= self.next_led_toggle:
                self.led.value = not self.led.value
                self.next_led_toggle = now + LED_IDENTIFY_MS
            return

        if self.provisioned:
            if self.led.value:
                self.led.value = False
            return

        if now >= self.next_led_toggle:
            self.led.value = not self.led.value
            self.next_led_toggle = now + LED_BLINK_MS
