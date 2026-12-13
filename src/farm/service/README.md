# CAN service

Generates mock environment readings, streams them to the API, and writes one
history row per environment per minute. Real CAN is not implemented yet.

Contributor rules: [`AGENTS.md`](./AGENTS.md).

## Run

```bash
uv run python service.py --init-db           # create schema, exit
uv run python service.py 1 2 --interval 1    # two environments
```

`service.py` is a shim; the code is in `cangrow_service/`. Other flags:
`--api-url`, `--profile-id` (1), `--seed`, `--light-cycle` (300),
`--heat-cycle` (240). A cycle of `0` uses the real photoperiod or thermostat
instead of the demo toggle.

## Threads

- main — arguments, database setup, signals, shutdown.
- `environment-<id>` — sample, hand to sinks, sleep. One per environment id.
- `history-writer` — drain the queue, write batches.

Workers never open a database session, and each environment id is touched by one
thread only, so no locks are needed.

## Sinks

`Sink` has four methods: `start`, `on_sample`, `flush(environment_id)`, `close`.

- `LiveApiSink` posts every sample to the API, 5 s timeout, failures logged at
  most once a minute, summary every 10 s. An outage just drops readings.
- `HistorySink` holds the last sample of each minute and enqueues it when the
  minute closes, stamped at the minute start. Queue is bounded at 1000 and drops
  with a warning when full. The writer thread commits batches of 100; a failed
  batch is logged and dropped.

## Time

Epoch milliseconds. The POST body has no timestamp, so the API stamps live rows
on arrival, while history rows use the minute start. Internal datetimes are naive
local time.

## Database

The service owns it: `bootstrap_database` sets WAL and runs `create_all` on every
start. No migrations. `--init-db` prepares a database for running the API alone.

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
- One blocking POST per environment per interval; threads scale with
  environments.
