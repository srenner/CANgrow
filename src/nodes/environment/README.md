# Environment node firmware

CircuitPython firmware for the CANgrow Environment node: RP2040 CAN Feather
(MCP25625) with a BME688 and three relay outputs.

## Files

| File | Purpose |
|---|---|
| `config.py` | Pins, node ID override, intervals, limits |
| `protocol.py` (common) | Frame encoding/decoding; pure `struct`, host-importable |
| `identity.py` (common) | Token, two-slot NVM record, factory reset |
| `sensors.py` | BME688 adapter |
| `relays.py` | Light/heat/humidity outputs with farm-owned state |
| `can_link.py` (common) | MCP2515 transport and bus-off recovery |
| `health.py` (common) | Work-time window statistics |
| `node.py` | Provisioning and control state machine |
| `code.py` | Hardware wiring and loop |

## Deploy

1. Flash CircuitPython on the Feather.
2. Copy these files flat into `CIRCUITPY/` (CircuitPython runs `code.py` on boot):
   - `src/nodes/common/protocol.py`
   - `src/nodes/common/identity.py`
   - `src/nodes/common/can_link.py`
   - `src/nodes/common/health.py`
   - every `.py` file in `src/nodes/environment/`
3. Copy these libraries to `CIRCUITPY/lib/`:
   - `adafruit_bme680`
   - `adafruit_mcp2515`
   - `adafruit_bus_device`
4. Leave `NODE_ID = 0` for production. A non-zero `NODE_ID` is a bench override
   only and is never written to NVM.

### Packaged release

From the repo root, build a user-ready zip with pinned libraries and an
installer:

```bash
python3 src/nodes/tools/build_release.py
# output: dist/cangrow-env-v2.zip
```

The first build downloads the pinned Adafruit CircuitPython bundle into
`~/.cache/cangrow-firmware/`; later builds reuse it, or pass `--bundle-zip` for
offline builds. The zip contains `firmware/` (copy into `CIRCUITPY/`), `install.py`,
and a `manifest.json` with checksums. Run the installer from the extracted
archive with `python3 install.py` (or `py install.py` on Windows); it preserves
an existing `config.py` unless `--reset-config` is passed.

The BME688 sits on the STEMMA/QT I2C bus at address `0x77`. CAN chip select,
reset, standby, and the SPI bus are the Feather's internal wiring; no external
pins are configured for CAN.

Light and heat are configured in `config.py` for active-high relay inputs:
light on D5 (GPIO5), heat on D6 (GPIO6). Humidity stays disabled with a `None`
pin; D9-D12 on the same header block are reserved for humidity, AC,
dehumidifier, and blower. Fit pulldown resistors on the relay inputs so they
stay off while the RP2040 pins are high-impedance during reset. With
`RELAY_ACTIVE_LOW = None` the whole bank stays inert; a `None` pin disables only
that output.

## Bus

- Classical CAN 2.0B, 500 kbit/s, 29-bit extended IDs, 8-byte little-endian
  payloads.
- The MCP2515 library is the only path on this board; native `canio` is not
  available on the Feather.
- Bus-off restarts the controller at most once per second.
- 120 ohm termination at the two physical ends of each segment only. The Feather
  has a TERM jumper; cut it on middle nodes.

## Protocol

ID layout:

```
bits 28..26  priority   (3)  0 = highest
bits 25..22  class      (4)
bits 21..6   node ID    (16)
bits 5..0    subtype    (6)
```

| Class | Subtype | Direction | Payload |
|---|---|---|---|
| `0x0` | `0x01` HELLO | node to farm | token(5), node_type(1), reserved(1), protocol(1) |
| `0x0` | `0x02` ASSIGN | farm to node | token(5), status(1), assigned_node_id(uint16) |
| `0x0` | `0x03` ASSIGN_ACK | node to farm | token(5), assigned_node_id(uint16), status(1) |
| `0x0` | `0x04` HEARTBEAT | node to farm | token(5), reserved(3) |
| `0x1` | command | farm to node | arg(1), seq(1), reserved(6 bytes) |
| `0x1` | `0x0C` REQUEST_STATE | node to farm | arg(1), seq(1), reserved(6 bytes) |
| `0x2` | `0x01` TELEMETRY | node to farm | temp int16 (0.01 degC), hum uint16 (0.01 %), gas uint16 (kOhm), flags(1), seq(1) |
| `0x3` | `0x01` VERSION | node to farm | fw_version(uint16), protocol_version(1), reserved(1), build_id(uint32) |
| `0x3` | `0x02` TIME | farm to node (broadcast) | epoch_ms(uint64, UTC); node field 0 |
| `0x3` | `0x03` DIAG | node to farm | uptime_s(uint32), loops(uint16), spikes(1), flags(1) |

HELLO and ASSIGN use the 16-bit FNV-1a token hash in the node field, folded to
16 bits by XOR-ing the halves and mapped to 1 if zero. ASSIGN_ACK, HEARTBEAT,
VERSION, DIAG, commands, and telemetry use the assigned node ID. VERSION frames
are sent with each heartbeat so provisioned nodes keep the farm's firmware
report current; heartbeat itself is liveness only. DIAG reports uptime in
seconds plus the 5 s loop count and count of loops that hit the 1 ms sleep
floor (CPU spike events); loops and spikes saturate, and 255 spikes means fully
saturated.

Status values: `0x00` ok, `0x01` unknown node, `0x02` conflict, `0x03` rejected,
`0x04` reassign, `0x05` revoke.

Commands: `0x01` light on, `0x02` light off, `0x03` heat on, `0x04` heat off,
`0x05` humidity on, `0x06` humidity off, `0x07` all off, `0x08` identify,
`0x09` factory reset, `0x0A` factory reset and new token, `0x0B` set heartbeat
interval (`interval_ms` uint32 in payload, clamped to 100 ms..60 s; runtime
only, default 5 s), `0x0C` request state (node to farm; the farm replies with one
`0x0D` set-relays frame), `0x0D` set relays (`arg` bits 0-2 are light, heat,
and humidity). The command `arg` byte is unused for other commands.

Telemetry flags: bit 0 light on, bit 1 heat on, bit 2 humidity on, bit 3 sensor
fault, bit 4 registered, bit 6 relays disabled.

## Provisioning

The node is unprovisioned until the farm assigns an ID. It blinks the red LED,
sends HELLO with random jitter, and retries with exponential backoff (0.5 s to
30 s). Outside a provisioning window the farm does not answer and the node keeps
retrying; there is nothing to configure on the node.

An ASSIGN for this node's token with status ok or reassign is persisted to NVM,
acknowledged on the new node ID, and used for commands and telemetry. Status
revoke clears the assignment. If two nodes share an ID with different tokens,
the higher token yields and re-enters discovery.

NVM holds two records in `microcontroller.nvm` (slots at 0 and 64, 18 bytes
each). Assigned ID 0 means unprovisioned. A factory reset clears the assignment
and keeps the token; the `0x0A` variant also generates a new token. On RP2040 a
write rewrites a whole flash sector, so a power loss mid-write can corrupt both
slots; the node then regenerates its token and asks to be re-adopted.

## Safety

- Relays are driven to inactive before anything else at boot.
- The node asks the farm for desired relay state once on boot (with the first
  heartbeat) and with every heartbeat. There is no node-side max-on timeout: a
  relay stays in the last commanded state until the farm sends an update, or
  the node loses power or resets.
- Three consecutive sensor read failures turn every relay off and set the sensor
  fault flag.
- No mains wiring guidance here. Relay and power work needs the hardware review.

## Untested

No hardware has run this firmware. The CAN frame builder/parser and identity
record were checked on a host; sensors, relays, the MCP2515 link, and the
provisioning handshake still need a bench test. The farm CAN service can now
provision and ingest environment nodes, but the full path has not been tested on
real hardware yet.
