# CANgrow

Modular, automated indoor gardening using a CAN Bus communication network.

CANgrow consists of three main parts: A Farm, Environments, and Plants.

The Farm is the brain of the system. It runs on a Raspberry Pi with a PiCAN hat and collects data, runs schedules, and hosts a website.

The Environment is the room or tent your plants grow in. You can have more than one. Each Environment is coupled with a RP2040 microcontroller with a MCP2515 CAN controller. The microcontroller monitors temperature, humidity, and air quality. It can control relays to activate lights, heaters, and more.

And a Plant is a plant. Each Plant is coupled with a a RP2040 microcontroller with MCP2515 CAN controller, and monitors soil moisture, and soil temperature. It can activate relays that control water flow, and measure the water usage.

All of these nodes are daisy-chained on a low voltage, reliable wired CAN bus network.

See [HARDWARE.md](HARDWARE.md).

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

## Generative AI Assets

- Claude Sonnet 4.5
  - 3D print designs in the [3dprint/ai_generated](3dprint/ai_generated/) folder
- Deepseek V 4.1 Flash
  - SVG images in the Vuejs assets/ai folder
  - Favicon (SVG and ICO) in the Vuejs public folder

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

- SQLite file: `src/farm/database/cangrow.db` (absolute path resolved from the
  shared package; override with `CANGROW_DATABASE_URL`)
- Schema is created by the CAN service with `SQLModel.metadata.create_all` on
  startup; run `uv run python service.py --init-db` from `src/farm/service` to
  create it without starting the simulation. There are no migrations.

### First-time setup

```bash
git clone git@github.com:srenner/CANgrow.git
cd CANgrow
uv sync                          # Python workspace: shared, api, service
cd src/farm/web && npm ci        # web dependencies
```

### MQTT broker (optional)

Readings normally reach the API over a local broker. Mosquitto is an optional
install on the farm node:

```bash
sudo dnf install -y mosquitto            # Fedora
sudo apt install -y mosquitto            # Raspberry Pi OS / Debian
sudo systemctl enable --now mosquitto    # Debian/Raspbian; Fedora too
```

Run it by hand with `mosquitto -v` instead of a service if you prefer. No
config, auth, or persistence is needed: everything stays on localhost.

A node without mosquitto sets

```bash
export CANGROW_MQTT_ENABLED=false
```

and both sides fall back together: the API skips its subscription and the
service posts to `POST /live/environment-history` instead of publishing.
`--sink mqtt` is refused while MQTT is disabled; `--sink http` always works.

### Start the Farm

```bash
./scripts/dev.sh
```

This opens a tmux session named `cangrow` with one window per service (`api`,
`service`, `web`). If nothing is listening on port 1883, it also starts a local
`mosquitto` window; otherwise it uses the broker already running.

The service publishes realistic mock environment data over MQTT. Pass a list of
environment ids to give each one its own firehose:

```bash
./scripts/dev.sh 1 2
```

Without ids it simulates environment `1`. If the script keeps attaching to a
session with dead panes, recreate the stack with:

```bash
./scripts/dev.sh --restart 1 2
```

You can also run the service on its own from `src/farm/service` with
`uv run python service.py 1 2`; use `--hz`, `--mqtt-host`, `--mqtt-port`,
`--profile-id`, and `--seed` to tune the stream. `--sink http` sends samples to
`--api-url` instead of MQTT. Broker settings default to
`CANGROW_MQTT_HOST`/`CANGROW_MQTT_PORT`, then `localhost:1883`. Lights and heat
toggle on short demo cycles (`--light-cycle`, `--heat-cycle`, in seconds) so
their on/off bands are visible in the live chart; pass `0` for either to use the
realistic daily photoperiod or thermostat hysteresis instead. `service.py` is a
shim; the code is in `cangrow_service/` (see `src/farm/service/README.md`).

### Firehose rate

Every simulated node sends at one system-wide interval: 250 ms (4 Hz) by
default, configurable with `CANGROW_FIREHOSE_INTERVAL_MS` (100–60000 ms) or
`--hz` for a single run. Per-node overrides live in the `node_rate` table and are
served by the API, so a node can send faster or slower than the rest:

```bash
# every 1 s for environment 1, every 250 ms for environment 2
curl -X PUT localhost:8000/node-rate/environment/1 -H 'content-type: application/json' -d '{"interval_ms": 1000}'
curl -X DELETE localhost:8000/node-rate/environment/1   # back to the default
```

The service re-reads the table every 5 s; no restart needed. A stored override
wins over `--hz`. `kind` is `environment` or `plant`, so future node types reuse
the same table.
