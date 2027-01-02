# Plant Node Firmware

CircuitPython firmware for the CANgrow Plant node: soil moisture, soil
temperature, water valve, and flow meter on an Adafruit RP2040 CAN Feather with
MCP2515.

## Deploy

Copy these files flat into `CIRCUITPY/` (CircuitPython runs `code.py` on boot):

- `src/nodes/common/protocol.py`
- `src/nodes/common/identity.py`
- `src/nodes/common/can_link.py`
- `src/nodes/common/health.py`
- every `.py` file in `src/nodes/plant/`

Also copy the libraries into `CIRCUITPY/lib/`:

- `adafruit_seesaw` (and its dependency `adafruit_bus_device`)
- `adafruit_mcp2515`
- `adafruit_bus_device`

`countio` is built into CircuitPython on the RP2040.

### Packaged release

From the repo root, build a user-ready zip with pinned libraries and an
installer:

```bash
python3 src/nodes/tools/build_release.py --node plant
# output: dist/cangrow-plant-v2.zip
```

The first build downloads the pinned Adafruit CircuitPython bundle into
`~/.cache/cangrow-firmware/`; later builds reuse it, or pass `--bundle-zip` for
offline builds. The zip contains `firmware/` (copy into `CIRCUITPY/`), `install.py`,
and a `manifest.json` with checksums. Run the installer from the extracted
archive with `python3 install.py` (or `py install.py` on Windows); it preserves
an existing `config.py` unless `--reset-config` is passed.

## Files

| File | Layer | Host-importable? | Responsibility |
|---|---|---|---|
| `config.py` | data | yes | Pins, IDs, intervals, caps, versions |
| `protocol.py` (common) | pure | yes | ID packing, payload encode/decode, token hash |
| `identity.py` (common) | logic + NVM | mostly | Token, two-slot NVM record, node-type check |
| `node.py` | pure state machine | yes | Provisioning, commands, telemetry, flow stall |
| `valve.py` | logic + `digitalio` | no | Valve output, boot-closed, max-on deadline |
| `flow.py` | logic + `countio` | no | Pulse counter, flow rate |
| `sensors.py` | adapter | no | STEMMA soil sensor wrapper |
| `can_link.py` (common) | adapter | no | MCP2515 setup, send/poll, bus-off restart |
| `health.py` (common) | pure | yes | Work-time window statistics |
| `code.py` | wiring | no | Boot order + main loop |

Shared modules take node-specific values as arguments and never import
`config`; each node image supplies its own `config.py` on the device.

## Wire protocol

Discovery, ASSIGN/ACK, heartbeat, VERSION/TIME/DIAG reporting, and conflict
resolution are identical to the environment node. TIME is a broadcast every 1 s
with epoch milliseconds (UTC); DIAG reports uptime in seconds plus the 5 s loop
count and 1 ms-sleep CPU spike events (spikes saturate at 255 = fully
saturated), sent every 5 s while provisioned. Plant-specific parts:

- Node type code `0x02`, token name `cangrow-plant-<8 charset>`.
- Commands:
  - `0x20 VALVE_ON` (`arg` = max seconds due one-byte bus field; `0` means `VALVE_DEFAULT_ON_MS`)
  - `0x21 VALVE_OFF`
  - shared `0x07 ALL_OFF`, `0x08 IDENTIFY`, `0x09 FACTORY_RESET`,
    `0x0A FACTORY_RESET_NEW_TOKEN`, `0x0B SET_HEARTBEAT` (`interval_ms` uint32,
    clamped to 100 ms..60 s; runtime only, default 5 s)
- Plant commands use their own range so a stray environment command cannot open
  the valve.
- Telemetry (`CLASS_TELEMETRY`, subtype `0x01`), 8 bytes LE:

  | Bytes | Field | Units |
  |---|---|---|
  | 0-1 | soil temperature int16 | 0.01 °C |
  | 2-3 | soil moisture uint16 | raw capacitance (about 200 dry to 2000 wet) |
  | 4-5 | flow uint16 | mL/min |
  | 6 | flags | see below |
  | 7 | seq | 8-bit counter |

- Plant telemetry flags: bit0 valve open, bit1 sensor fault, bit2 registered,
  bit3 valve capped, bit4 valve disabled, bit5 flow stalled, bit6 flow meter
  disabled, bit7 flow active.

Telemetry goes out every second while provisioned, even when the soil sensor is
missing; in that case moisture and temperature read 0 and bit1 is set. The
environment node stays silent without a sensor, but a plant still needs to
report valve state and flow.

Soil temperature and soil moisture are smoothed: every reading moves the
reported value 1/8 of the way toward the new value. Each filter restarts from
the first good reading after boot, reprovisioning, or a sensor fault.

## Safety

- The valve is driven closed before any other hardware at boot.
- `VALVE_ACTIVE_LOW` and `VALVE_RELAY_PIN` are `None` until the hardware
  review. Until then the valve is inert; commands are ignored and bit4 is set.
- Every opening sets a deadline (`VALVE_MAX_ON_MS` = 120_000 ms hard cap, command
  `arg` seconds or 30_000 ms default). `update()` closes the valve when it expires.
- A soil sensor that fails 3 reads, or is missing at boot, closes the valve and
  sets the sensor-fault flag. The flag clears on a good read; the valve does not
  reopen on its own.
- With the flow meter enabled, a valve open for `FLOW_STALL_MS` (3_000 ms) with zero
  pulses is flagged as flow stalled. The node does not close the valve; it stays
  under farm control and is still bounded by the max-on deadline. The flag clears
  when flow is seen again or on reboot, and re-arms when flow stops again.
- Revoke and factory reset close the valve.
- The node never waters on its own; only a farm command opens the valve.

## Untested

Nothing here has run on real hardware. Specifically unverified:

- MCP2515 link, provisioning handshake, and NVM persistence on the RP2040.
- Seesaw soil sensor reads at `0x36` on `STEMMA_I2C()`.
- `countio` pulse counting and the 450 pulses/litre flow scaling.
- Valve relay polarity and boot-closed level (pins are intentionally unset).
- Flow stall cutoff timing.

The pure modules (`protocol.py`, `node.py`) and the identity record can be
exercised on a host with fake link/sensor/valve/flow objects.
