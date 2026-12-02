# CANgrow

Modular, automated indoor gardening using a CAN Bus communication network.

CANgrow consists of three main parts: A Farm, Environments, and Plants.

The Farm is the brain of the system. It runs on a Raspberry Pi with a PiCAN hat and collects data, runs schedules, and hosts a website.

The Environment is the room or tent your plants grow in. You can have more than one. It runs on a RP2040 microcontroller with a MCP2515 CAN controller and monitors temperature, humdity, and air quality. It can control relays to activate lights, heaters, and more.

And a Plant is a plant. Each Plant runs on a RP2040 microcontroller with MCP2515 CAN controller, and monitors soil moisture, and soil temperature. It can activate relays that control water flow, and measure the water usage.

All of these nodes are daisy-chained on a low voltage, reliable wired CAN bus network.

## Partial hardware list

- Raspberry Pi - [Raspberry Pi 5 - 2 GB RAM](https://www.adafruit.com/product/6007)
- CAN Bus board - [PiCAN3 CAN Bus Board for Raspberry Pi 4 with 3A SMPS And RTC](https://copperhilltech.com/pican3-can-bus-board-for-raspberry-pi-4-with-3a-smps-and-rtc/)

- Microcontroller - [Adafruit RP2040 CAN Bus Feather with MCP2515 CAN Controller - STEMMA QT](https://www.adafruit.com/product/5724)
- Environment sensor - [Adafruit BME688 - Temperature, Humidity, Pressure and Gas Sensor - STEMMA QT](https://www.adafruit.com/product/5046)
- Soil sensor - [Adafruit STEMMA Soil Sensor - I2C Capacitive Moisture Sensor - JST PH 2mm](https://www.adafruit.com/product/4026)
- Water valve - [Brass Liquid Solenoid Valve - 12V - 1/2 Inch G / BSP Thread](https://www.adafruit.com/product/996)
- Water flow sensor - [Liquid Flow Meter - Plastic 1/2" NPS Threaded](https://www.adafruit.com/product/828)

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
- Vue.js (Tailwindcss, DaisyUI, Chartjs)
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
  - Documentation in the [doc/ai_generated](doc/ai_generated) folder
  - 3D print designs in the [3dprint/ai_generated](3dprint/ai_generated/) folder
  - SVG images in the Vuejs assets/ai folder

## Getting Started

### Prerequisites

- **uv** — manages Python and the backend workspace (Python 3.13). The version is
  pinned in `.python-version`.
- **Node** 20.19+ or 22.12+ for the web UI.
- Raspberry Pi + PiCAN hardware is **not** required for software work; the CAN
  service currently emits mock readings.

### First-time setup

```bash
git clone git@github.com:srenner/CANgrow.git
cd CANgrow
uv sync                          # Python workspace: shared, api, service
cd src/farm/web && npm ci        # web dependencies
```

`uv sync` creates **one** virtualenv at the repo root (`.venv`). Do not create
per-package venvs.

### Start the stack (three terminals)

**1. API**

```bash
cd src/farm/api
uv run uvicorn main:app --reload --port 8000
```

Serves <http://localhost:8000>; interactive docs at <http://localhost:8000/docs>.

**2. CAN service (mock data)**

```bash
cd src/farm/service
uv run python service.py
```

While `test_mode` is `True` (`service.py:12`) it POSTs a fake reading to
`/live/environment-history` every 0.2 s. No CAN traffic is read or written yet.

**3. Web UI**

```bash
cd src/farm/web
npm run dev
```

Serves <http://localhost:5173>. It talks to the API at `localhost:8000` and
`ws://localhost:8000` (currently hardcoded).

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

- SQLite file: `src/farm/database/cangrow.db` (path from `shared.config.Settings`,
  relative to the API's working directory).
- Schema is created by `SQLModel.metadata.create_all` on API startup. There are no
  migrations.
- **Changing a model may require a reset.** Back the file up first, then delete it
  and let the API recreate it on next start.
- History tables are never written yet. Live data lives only in the in-memory cache
  and is lost when the API restarts.

### Smoke checks

```bash
cd src/farm/api     && uv run python -c "import main"
cd src/farm/service && uv run python -c "import can, requests, shared"
cd src/farm/web     && npm run type-check && npm run lint && npm run test:unit -- --run
```

There is no Python test suite and no Python linter configured yet.

### Troubleshooting

| Symptom | Fix |
| --- | --- |
| `No interpreter found for Python 3.13` | Python downloads are set to manual: `uv python install 3.13` |
| `ModuleNotFoundError: No module named 'shared'` | Run `uv sync` at the repo root; `shared` is installed by the workspace, not by a separate pip install |
| Web UI can't reach the API | Both are hardcoded to `localhost`. Check ports 8000/5173 and the CORS origins in `api/main.py` |
| Need a clean database | Stop the API, move `cangrow.db` aside, restart; `create_all` recreates it |
| Weird import error from `models_deprecated.py` | That module has a broken import and is unused. Ignore or delete it |

### Hardware and safety

- There is **no CAN implementation** yet: node firmware is a stub loop and the
  service sends mock data.
- Relays control lights, heaters, and the water valve. Treat control changes as
  fail-safe: valve closed, bounded schedules, heaters never left on indefinitely.

