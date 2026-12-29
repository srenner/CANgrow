# AGENTS.md — CAN service

Inherits `../../AGENTS.md`.

## Scope

The service simulates environment readings by default and can bridge real
SocketCAN environment and plant nodes with `--can-channel`. Both publish to MQTT
(or HTTP with `--sink http`) and persist minute-level history; linked plant nodes
also persist soil readings to `PlantHistory`.

## Layout

`service.py` is a shim; the code is in `cangrow_service/`. `cli.py` parses and
dispatches, `runner.py` owns simulation threads and shutdown, `heartbeat.py`
reports service liveness to the API, `simulation/` is the pure model, `sinks/`
holds each consumer, and `can/` holds protocol, transport, node registry,
telemetry router, worker loop, control server, and CAN runner. Add consumers as
sinks, not branches in the sample loop.

## Ownership

- The service **owns the database**: it creates the schema via
  `shared.db.bootstrap_database` before starting workers. The API never calls
  `create_all`.
- `--init-db` bootstraps the schema and exits; use it when running the API alone.
- The API is optional for persistence: history rows are written even when the
  live POST endpoint is down.

## History writes

- One `EnvironmentHistory` row per environment per closed minute, from the last
  sample of that minute, stamped at the minute start in epoch milliseconds.
- Partial minutes flush on shutdown; a restart in the same minute can produce one
  duplicate row.
- Workers never open a session. They enqueue on a bounded queue and one
  `history-writer` thread commits in batches. A full queue or a failed batch
  drops rows and logs; neither may stop sampling.
- WAL is enabled at bootstrap so the API can read while the service writes.

## Conventions

- Use module loggers, never `print()`.
- Keep the live POST interval independent of the persistence interval.
- Do not add migrations until the owner asks; `create_all` is the only schema
  mechanism.
