# AGENTS.md — CAN service

Inherits `../../AGENTS.md`.

## Scope

`service.py` currently streams mock environment readings to the API and persists
minute-level history. Real CAN RX/TX is not implemented yet.

## Ownership

- The service **owns the database**: it creates the schema via
  `shared.db.bootstrap_database` before starting workers. The API never calls
  `create_all`.
- `--init-db` bootstraps the schema and exits; use it when running the API alone.
- The API is optional for persistence: history rows are written even when the
  live POST endpoint is down.

## History writes

- One `EnvironmentHistory` row per environment per closed minute.
- Values come from the **last sample** of the minute; `datetime` is the minute
  start in epoch milliseconds.
- Partial minutes are flushed on shutdown, so a restart inside the same minute
  can produce one duplicate row for that minute.
- DB errors are logged and the minute is dropped; they must never stop the
  sample loop.
- WAL mode is enabled at bootstrap so the API can read while the service writes.

## Conventions

- Use module loggers, never `print()`.
- Keep the live POST interval independent of the persistence interval.
- Do not add migrations until the owner asks; `create_all` is the only schema
  mechanism.
