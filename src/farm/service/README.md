# CAN service

Simulates environment readings or bridges real SocketCAN nodes to MQTT/HTTP and
minute history. Contributor rules and architecture: [`AGENTS.md`](./AGENTS.md).

## Run (simulation)

```bash
uv run python service.py --init-db            # create schema, exit
uv run python service.py --seed-db            # create schema + seed data, exit
uv run python service.py 1 2                  # two mock environments
```

`service.py` is a shim; code lives in `cangrow_service/`.

## Run (real CAN)

Bring up a 500 kbit/s SocketCAN interface, then:

```bash
sudo ip link set can0 type can bitrate 500000
sudo ip link set can0 up
uv run python service.py --can-channel can0 --sink http
```

Nodes are auto-adopted from `HELLO` as `discovered`; link them from the Nodes
UI to start routing telemetry. Environment nodes feed environment live/history;
plant nodes feed soil live readings and one `PlantHistory` row per plant per
minute. Raw soil capacitance is stored in history; the API derives moisture
percent from the shared calibration table. The service also tracks each plant's
observed soil-moisture and soil-temperature lows and highs and persists them to
the plant's min/max columns when a new extreme is reached. Faulted plant sensor
readings are stored with null soil values and ignored for range tracking.
Unknown heartbeats are ignored.

Commands go through the service's local control socket:

```bash
uv run python canctl.py identify 1
uv run python canctl.py all-off 1
uv run python canctl.py factory-reset 1
uv run python canctl.py set-heartbeat 1 --interval-ms 5000
uv run python canctl.py heat-on 1
uv run python canctl.py heat-off 1
```

The service resolves relay state for each linked environment node: light
follows the active schedule (`light_status` from the environment's primary crop
and current stage), heat follows the manual `heat-on`/`heat-off` state held in
memory, and humidity stays off. Environments with no active schedule (or no
primary crop) resolve to all off. On every environment telemetry frame the
service compares the reported relay flags with the desired state and sends one
set-relays frame with the full desired state when they differ. A node also asks
for state once on boot and with every heartbeat, and the service replies with
one set-relays frame carrying all three outputs. A service restart forgets the
manual heat state, so the next request is
answered with light from the schedule and heat off. Relays have no node-side
max-on timeout.

## Common flags

- `--sink mqtt|http` (default `mqtt`, or `http` when `CANGROW_MQTT_ENABLED=false`)
- `--mqtt-host`, `--mqtt-port` (default `CANGROW_MQTT_HOST`/`PORT`, then `localhost:1883`)
- `--api-url`, `--seed`, `--light-cycle`, `--heat-cycle`
- `--can-channel`, `--can-interface` (`socketcan`), `--control-socket` (`/tmp/cangrow-control.sock`)

## Live CAN bus frames

In real CAN mode the service taps every RX/TX frame in the CAN worker and
batches it to `POST /live/can-frames` on the API. The service attributes frames
it can resolve to a node record ID; the browser does not infer ownership from
labels. The tap also posts in-memory per-node receive/transmit counters, a
five-second frame rate, and the last-frame timestamp to
`POST /live/can-node-stats` once a second. Counters reset when the service
restarts. The tap is best effort: if the API is slow or down, queued frames are
dropped rather than blocking the CAN loop. Live node presence and firmware
fields stay in service memory and are pushed to the API's live overlay about once
per second; SQLite is updated in one batched write-behind flush every 60 s and
on shutdown. VERSION frames update the node's firmware version, protocol version,
and report time immediately in memory; the latest report is kept, with no
firmware history. In CAN mode the worker broadcasts a TIME frame every 1 s with
epoch milliseconds (UTC), and decodes node DIAG frames to expose uptime in
seconds plus 5 s loop and CPU-spike counts in the live node overlay. The dashboard uses one topic-based socket
(`/live/ws/dashboard`) whose subscriptions follow the status/full views of
its widgets: it receives CAN frames only while the CAN bus terminal is in its
full view, the CAN summary only while the status bar is active, and no live
topics when everything is dismissed. On socket failure the dashboard falls
back to REST polling and the existing `/live/ws/can-bus` socket for CAN frames.

## Service liveness

The service posts `POST /system/heartbeat` every 5 s with its active sink mode,
MQTT connection state, and CAN interface state in CAN mode. `GET
/system/status` reports online after a fresh heartbeat only when the active
transport is connected (MQTT in `mqtt` mode) and the CAN interface exists and
is up; a missing/down interface or 15 s without a heartbeat is offline. The
dashboard uses this for the farm controller badge independent of how many CAN
nodes are online.
