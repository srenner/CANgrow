# CAN service

Generates mock environment readings, publishes them over MQTT, and writes one
history row per environment per minute. The legacy HTTP live endpoint is still
available with `--sink http`. Real CAN is not implemented yet.

Contributor rules: [`AGENTS.md`](./AGENTS.md).

## Run

```bash
uv run python service.py --init-db            # create schema, exit
uv run python service.py --seed-db            # create schema + seed data, exit
uv run python service.py 1 2                  # two environments
```

`service.py` is a shim; the code is in `cangrow_service/`. Other flags:
`--sink` (`mqtt` by default, or `http`), `--mqtt-host`, `--mqtt-port`,
`--api-url`, `--seed`, `--light-cycle` (300), `--heat-cycle` (240). A cycle of `0` uses the real photoperiod or thermostat
instead of the demo toggle.

MQTT settings default to `CANGROW_MQTT_HOST`/`CANGROW_MQTT_PORT`, then
`localhost:1883`. `CANGROW_MQTT_ENABLED=false` makes `--sink http` the default
and refuses `--sink mqtt`, matching the API, which then does not subscribe.

## Sample rate

All simulated nodes share one fixed 250 ms interval (4 Hz).

## Threads

- main — arguments, database setup, signals, shutdown.
- `environment-<id>` — sample, hand to sinks, sleep. One per environment id.
- `mqtt-writer` — publish queued samples (MQTT sink only).
- `history-writer` — drain the queue, write batches.
- `stage-advancer` — advance crops whose current stage deadline elapsed, including
  catch-up transitions after downtime.

Workers never open a database session, and each environment id is touched by one
thread only, so no locks are needed.

## Sinks

`Sink` has four methods: `start`, `on_sample`, `flush(environment_id)`, `close`.

- `MqttSink` publishes every sample to `cangrow/env/<id>/raw` (QoS 0) and a
  retained `.../state` snapshot at most once per second (QoS 1), plus a retained
  `cangrow/service/status` with a will message. A bounded queue and one writer
  thread keep a slow or missing broker from stalling sampling.
- `LiveApiSink` posts every sample to the API, 5 s timeout, failures logged at
  most once a minute, summary every 10 s. An outage just drops readings.
- `HistorySink` holds the last sample of each minute and enqueues it when the
  minute closes, stamped at the minute start. Queue is bounded at 1000 and drops
  with a warning when full. The writer thread commits batches of 100; a failed
  batch is logged and dropped.

Only one transport sink runs per service: `--sink mqtt` or `--sink http`.

## Time

Epoch milliseconds. MQTT readings carry `at` (capture time). The HTTP POST body
has no timestamp, so the API stamps live rows on arrival, while history rows use
the minute start. Internal datetimes are naive local time.

## Database

The service owns it: `bootstrap_database` sets WAL and runs `create_all` on every
start. No migrations. `--init-db` prepares a database for running the API alone.
`--seed-db` also inserts one environment node, one plant node, and the
`Primary Tent` environment linked to the environment node. Seeding is
idempotent and fills a missing `Primary Tent` node link on repeated runs.

## Shutdown

`SIGINT` or `SIGTERM` sets one stop event, then: join workers (5 s), let each
worker flush its own minute, close sinks, dispose the engine. The writer stops
last so no completed minute is lost.

## Adding a sink

Implement the four methods, keep state keyed by environment id, never block on
unbounded I/O, and add it to the list in `cli.main`.

## Known behavior

- Restarting inside a minute can duplicate that minute's row.
- A failed batch loses up to 100 rows, one minute per environment.
- One publish per environment per 250 ms interval, plus a 1 Hz retained state message.
