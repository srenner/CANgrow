# CANgrow

Modular, automated indoor gardening using a CAN Bus communication network.

CANgrow consists of three main parts: A Farm, Environments, and Plants.

The Farm is the brain of the system. It runs on a Raspberry Pi with a PiCAN hat and collects data, runs schedules, and hosts a website.

The Environment is the room or tent your plants grow in. You can have more than one. Each Environment is coupled with a RP2040 microcontroller with a MCP2515 CAN controller. The microcontroller monitors temperature, humidity, and air quality. It can control relays to activate lights, heaters, and more.

And a Plant is a plant. Each Plant is coupled with a a RP2040 microcontroller with MCP2515 CAN controller, and monitors soil moisture, and soil temperature. It can activate relays that control water flow, and measure the water usage.

All of these nodes are daisy-chained on a low voltage, reliable wired CAN bus network.

See [HARDWARE.md](HARDWARE.md).

## Raspberry Pi / PiCAN Pinout

| Function      | Communication | GPIO Pin | Pin on board | Hookup                  |
| ------------- | ------------- | -------- | ------------ | ----------------------- |
| Digital pulse | CAN           | GPIO13   | D13          | Water meter yellow wire |
| CAN_STANDBY   | CAN           | GPIO16   |              |                         |
| CAN_TX0_RTS   | CAN           | GPIO17   |              |                         |
| CAN_RESET     | CAN           | GPIO18   |              |                         |
| CAN_CS        | CAN           | GPIO19   |              |                         |
| CAN_INTERRUPT | CAN           | GPIO22   |              |                         |
| CAN_RX0_BF    | CAN           | GPIO23   |              |                         |
| SDA0          | I2C           | GPIO24   | D24          | Soil sensor white wire  |
| SCL0          | I2C           | GPIO25   | D25          | Soil sensor green wire  |

## Software Stack

### Farm Node

- FastAPI
- SQLite
- Vue.js (Tailwindcss, DaisyUI, uPlot)
- Message service in Python

### Environment Nodes

- CircuitPython
- TBD

### Plant Nodes

- CircuitPython
- TBD

## Generative AI Coding

- See AGENTS.md. Human contributors are expected to fully understand their code.

## Generative AI Artifacts

- Claude Sonnet 4.5
  - 3D print designs in the [3dprint/ai_generated](3dprint/ai_generated/) folder
- Deepseek V 4.1 Flash
  - SVG images in the Vuejs assets/ai folder

## Getting Started

### Python workspace

The repo is a uv workspace rooted at `pyproject.toml` with three members:
`src/farm/shared` (installable library), `src/farm/api` and
`src/farm/service` (applications). One `uv.lock` and one `.venv` at the root
serve all three.

```bash
uv sync                                    # install / refresh the environment
uv lock                                    # after changing any member's deps
uv add --package cangrow-api <package>     # add a dependency to the API
uv add --package cangrow-service <package> # add a dependency to the service
```

### Database

- SQLite file: `src/farm/database/cangrow.db`
- Schema is created by `SQLModel.metadata.create_all` on API startup. There are no migrations.

### First-time setup

```bash
git clone git@github.com:srenner/CANgrow.git
cd CANgrow
uv sync                          # Python workspace: shared, api, service
cd src/farm/web && npm ci        # web dependencies
```

### Start the Farm

```bash
./scripts/dev.sh
```

This opens a tmux session named `cangrow` with one window per service (`api`, `service`, `web`).

The service streams realistic mock environment data. Pass a list of environment
ids to give each one its own firehose:

```bash
./scripts/dev.sh 1 2
```

Without ids it simulates environment `1`. If the script keeps attaching to a
session with dead panes, recreate the stack with:

```bash
./scripts/dev.sh --restart 1 2
```

You can also run the service on its own from `src/farm/service` with
`uv run python service.py 1 2`; use `--interval`, `--api-url`, `--profile-id`,
and `--seed` to tune the stream. Lights and heat toggle on short demo cycles
(`--light-cycle`, `--heat-cycle`, in seconds) so their on/off bands are visible
in the live chart; pass `0` for either to use the realistic daily photoperiod or
thermostat hysteresis instead.
