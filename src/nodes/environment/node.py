"""Environment node state machine: provisioning, commands, telemetry.

This module is hardware-free apart from the objects passed in, so it can be
imported on a host. ``code.py`` wires the real adapters.

Provisioning is windowed on the farm side. The node announces itself with HELLO
and backoff until an ASSIGN for its token arrives. Outside a provisioning window
the farm simply does not answer, and the node keeps blinking and retrying.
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
    READ_INTERVAL_MS,
    REPORT_INTERVAL_MS,
    SENSOR_FAIL_LIMIT,
)

IDENTIFY_MS = 2_000
LED_BLINK_MS = 500
LED_IDENTIFY_MS = 100


class Node:
    def __init__(self, identity, link, sensor, relays, led=None, pwm_outputs=None):
        self.identity = identity
        self.link = link
        self.sensor = sensor
        self.relays = relays
        self.led = led
        self.pwm_outputs = pwm_outputs

        self.provisioned = False
        self.override = False
        self.node_id = 0

        self.temperature = None
        self.humidity = None
        self.gas_ohms = None
        self.sensor_fault = False
        self.sensor_fail_count = 0

        self.seq = 0
        self.next_read = 0.0
        self.next_report = 0.0
        self.next_heartbeat = 0.0
        self.heartbeat_interval_ms = HEARTBEAT_INTERVAL_MS

        self.hello_sent = False
        self.assign_deadline = 0.0
        self.retry_at = 0.0
        self.backoff = HELLO_RETRY_MIN_MS

        self.last_farm_rx = None
        self.farm_time_ms = None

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
            self._read_sensor(now)
            self._maybe_heartbeat(now)
            self._maybe_report(now)
        else:
            self._maybe_hello(now)

    # Frames ---------------------------------------------------------------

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
            elif frame_class == protocol.CLASS_CONFIG:
                if node_id == 0 and subtype == protocol.SUBTYPE_TIME:
                    epoch_ms = protocol.decode_time(data)
                    if epoch_ms is not None:
                        self.last_farm_rx = now
                        self.farm_time_ms = epoch_ms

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

        # A repeated ASSIGN for the ID we already hold needs no NVM write.
        if self.provisioned and not self.override and assigned_id == self.node_id:
            self._send_assign_ack(protocol.STATUS_OK)
            return

        stored = self.identity.save(assigned_id)
        if not stored and self.identity.persistent:
            # Keep the old assignment; the farm will retry.
            self._send_assign_ack(protocol.STATUS_REJECTED)
            return

        self.node_id = assigned_id
        self.provisioned = True
        self.override = False
        self.next_read = 0.0
        self.next_report = 0.0
        self.next_heartbeat = now
        self._send_assign_ack(protocol.STATUS_OK)

    def _handle_conflict(self, other_token, now):
        # Both nodes hear each other. Only the higher token yields, so exactly
        # one of them re-enters discovery.
        if self.identity.token > other_token:
            self._revoke(now)

    def _revoke(self, now):
        self.identity.save(0)
        self.provisioned = False
        self.override = False
        self.node_id = 0
        self.relays.all_off()
        if self.pwm_outputs:
            self.pwm_outputs.all_off()
        self._enter_discovery(now)

    def _handle_command(self, subtype, data, now):
        if subtype == protocol.CMD_PWM_SET:
            decoded_pwm = protocol.decode_pwm_set(data)
            if decoded_pwm is not None and self.pwm_outputs:
                index, duty, _seq = decoded_pwm
                self.pwm_outputs.set_duty(index, duty)
            return

        if subtype == protocol.CMD_SET_HEARTBEAT:
            decoded_interval = protocol.decode_heartbeat_interval(data)
            if decoded_interval is None:
                return
            interval_ms, _seq = decoded_interval
            self.heartbeat_interval_ms = min(
                protocol.MAX_HEARTBEAT_INTERVAL_MS,
                max(protocol.MIN_HEARTBEAT_INTERVAL_MS, interval_ms),
            )
            self.next_heartbeat = now + self.heartbeat_interval_ms
            return

        decoded = protocol.decode_command(data)
        if decoded is None:
            return
        arg, _seq = decoded

        if subtype == protocol.CMD_SET_RELAYS:
            self.relays.set_state(arg)
        elif subtype == protocol.CMD_LIGHT_ON:
            self.relays.set_light(True)
        elif subtype == protocol.CMD_LIGHT_OFF:
            self.relays.set_light(False)
        elif subtype == protocol.CMD_HEAT_ON:
            self.relays.set_heat(True)
        elif subtype == protocol.CMD_HEAT_OFF:
            self.relays.set_heat(False)
        elif subtype == protocol.CMD_HUMIDITY_ON:
            self.relays.set_humidity(True)
        elif subtype == protocol.CMD_HUMIDITY_OFF:
            self.relays.set_humidity(False)
        elif subtype == protocol.CMD_ALL_OFF:
            self.relays.all_off()
            if self.pwm_outputs:
                self.pwm_outputs.all_off()
        elif subtype == protocol.CMD_IDENTIFY:
            self.identify_until = now + IDENTIFY_MS
        elif subtype == protocol.CMD_FACTORY_RESET:
            self._factory_reset(now, regenerate=False)
        elif subtype == protocol.CMD_FACTORY_RESET_NEW_TOKEN:
            self._factory_reset(now, regenerate=True)

    def _factory_reset(self, now, regenerate):
        self.relays.all_off()
        if self.pwm_outputs:
            self.pwm_outputs.all_off()
        if regenerate:
            self.identity.regenerate()
        else:
            self.identity.save(0)
        self.provisioned = False
        self.override = False
        self.node_id = 0
        self._enter_discovery(now)

    # Sending --------------------------------------------------------------

    def _discovery_id(self):
        return protocol.token_hash(self.identity.token)

    def _send_hello(self):
        payload = protocol.encode_hello(
            self.identity.token,
            NODE_TYPE_CODE,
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
        self._send_state_request()

    def send_health(self, now_ms, loops, spikes):
        if not self.provisioned:
            return False
        payload = protocol.encode_diag(now_ms // 1000, loops, spikes)
        can_id = protocol.build_id(
            protocol.PRIORITY_CONFIG,
            protocol.CLASS_CONFIG,
            self.node_id,
            protocol.SUBTYPE_DIAG,
        )
        return self.link.send(can_id, payload)

    def _send_state_request(self):
        payload = protocol.encode_command(0, 0)
        can_id = protocol.build_id(
            protocol.PRIORITY_COMMAND,
            protocol.CLASS_COMMAND,
            self.node_id,
            protocol.CMD_REQUEST_STATE,
        )
        self.link.send(can_id, payload)

    def _send_version(self):
        payload = protocol.encode_version(BUILD_SEQ, PROTOCOL_VERSION)
        can_id = protocol.build_id(
            protocol.PRIORITY_CONFIG,
            protocol.CLASS_CONFIG,
            self.node_id,
            protocol.SUBTYPE_VERSION,
        )
        self.link.send(can_id, payload)

    def _maybe_report(self, now):
        if now < self.next_report or self.temperature is None:
            return
        self.next_report = now + REPORT_INTERVAL_MS

        temperature = _clamp(int(round(self.temperature * 100)), -32768, 32767)
        humidity = _clamp(int(round((self.humidity or 0) * 100)), 0, 65535)
        if self.gas_ohms is None:
            gas = 0
        else:
            gas = _clamp(int(round(self.gas_ohms / 1000)), 0, 65535)

        flags = self.relays.flags(self.provisioned, self.sensor_fault)
        payload = protocol.encode_telemetry(
            temperature, humidity, gas, flags, self.seq
        )
        can_id = protocol.build_id(
            protocol.PRIORITY_TELEMETRY,
            protocol.CLASS_TELEMETRY,
            self.node_id,
            protocol.SUBTYPE_TELEMETRY,
        )
        self.link.send(can_id, payload)
        self.seq = (self.seq + 1) & 0xFF
        if self.pwm_outputs:
            for index, duty in enumerate(self.pwm_outputs.duties()):
                payload = protocol.encode_pwm_telemetry(index, duty, self.seq)
                can_id = protocol.build_id(
                    protocol.PRIORITY_TELEMETRY,
                    protocol.CLASS_TELEMETRY,
                    self.node_id,
                    protocol.SUBTYPE_PWM_TELEMETRY,
                )
                self.link.send(can_id, payload)
                self.seq = (self.seq + 1) & 0xFF

    # Sensor and LED -------------------------------------------------------

    def _read_sensor(self, now):
        if now < self.next_read:
            return
        self.next_read = now + READ_INTERVAL_MS

        if self.sensor is None:
            if not self.sensor_fault:
                self.sensor_fault = True
                self.relays.all_off()
                if self.pwm_outputs:
                    self.pwm_outputs.all_off()
            return

        try:
            temperature, humidity, gas = self.sensor.read()
        except Exception:  # noqa: BLE001 - a dead sensor must not stop the loop
            self.sensor_fail_count += 1
            if self.sensor_fail_count >= SENSOR_FAIL_LIMIT:
                self.sensor_fault = True
                self.relays.all_off()
                if self.pwm_outputs:
                    self.pwm_outputs.all_off()
            return

        self.sensor_fail_count = 0
        self.sensor_fault = False
        self.temperature = temperature
        self.humidity = humidity
        self.gas_ohms = gas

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


def _clamp(value, minimum, maximum):
    if value < minimum:
        return minimum
    if value > maximum:
        return maximum
    return value
