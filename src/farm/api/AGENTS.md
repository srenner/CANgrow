# AGENTS.md — Farm API

Inherits `../../AGENTS.md`.

## Scope

FastAPI routers and application wiring for the Farm node. Shared models and
settings live in `src/farm/shared`; read that guide before changing the contract.

## Layout

- `main.py`: app creation, routers, lifespan, CORS.
- `routers/*_router.py`: one router per resource.
- Models: `src/farm/shared/src/shared/models/`.

## Conventions

- Use the schema family for each entity:
  `X` (table), `XCreate`, `XPatch` (every field optional), `XPublic`.
- Give every route a unique camelCase `operation_id`. The generated frontend SDK
  derives class and method names from it.
- Soft-delete with `is_active`; do not hard-delete rows in normal flows.
- Use one shared engine and a `get_session` dependency. Do not create a new engine
  per router. Do not enable `echo=True` outside temporary debugging.
- Raise `HTTPException(status_code=..., detail=...)`. Return 404 for missing
  records; do not use 204 as an error.
- Store and return epoch milliseconds.
- Read configuration through `shared.config.Settings`; do not depend on the
  process working directory for database paths.
- Use module loggers, never `print()`.

## Persistence

- `create_all` is the only schema mechanism. There are no migrations.
- History persistence is **not implemented**. If adding it, write to SQLite in
  batches, then update the live cache. A restart must lose at most a few seconds.
- WebSocket broadcasts must be filtered by `environment_id`. Support multiple
  concurrent sockets per environment.

## Known landmines

- `shared/live_cache.py` compares millisecond timestamps to a seconds cutoff, so
  entries never expire.
- `shared/models/base_table.py` mixes seconds and milliseconds in `updated_at`.
- `shared/models/environment.py` makes `environment_profile_id` required in
  `EnvironmentPatch`.
- `routers/live_router.py` broadcasts every environment's data to every client.
- `models_deprecated.py` has a broken import; do not use or extend it.

## Verify

After approval:

```bash
cd src/farm/api
uv run uvicorn main:app --reload --port 8000
```

If endpoints change, ask before running `npm run openapi-ts` in the web project.
