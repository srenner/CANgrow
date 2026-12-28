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

- Model the operations the API exposes: `X` (table), `XPublic` (read), plus
  `XCreate`/`XPatch` only when a route needs them.
- `XPatch` must make every field optional.
- Don't add unused schemas for symmetry.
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
- The schema is **owned by the CAN service**: it creates the database and tables
  on startup. The API never creates tables and fails if the DB is missing.
  Bootstrap a standalone API dev DB with
  `cd src/farm/service && uv run python service.py --init-db`.
- The service persists one `EnvironmentHistory` row per environment per minute.
  Live history still comes from the in-memory cache.
- Live readings arrive over MQTT (`mqtt_bridge.py`, subscribing to
  `cangrow/env/+/state` and `cangrow/plant/+/state`). The legacy
  `POST /live/environment-history` still works; plant soil readings use
  `POST /live/plant-history`.
- `/system/status` reports CAN service liveness from the service's periodic
  `POST /system/heartbeat`; the heartbeat includes the active sink mode, MQTT
  connection state, and CAN interface state, and goes stale after 15 s.
- Mosquitto is optional: with `CANGROW_MQTT_ENABLED=false` the lifespan skips the
  bridge and live readings only arrive over HTTP POST. The service makes the same
  choice, so the two sides stay aligned.
- WebSocket broadcasts must be filtered by `environment_id`. Support multiple
  concurrent sockets per environment.

## Known landmines

- `shared/live_cache.py` prunes on item timestamps, which must be epoch
  milliseconds.
- `shared/models/environment.py` stores the environment's `primary_crop_id`;
  set it with PATCH after the crop exists. The primary crop's current stage
  drives the environment's active targets.
- `shared/models/crop_stage.py` stores stage schedules and weekly bands; `day`
  is 0 (Monday) through 6 (Sunday), and `kind` is `light`, `temperature`, or
  `humidity`.
- `Plant` has no Patch schema at all.

## Verify

After approval:

```bash
cd src/farm/api
uv run uvicorn main:app --reload --port 8000
```

If endpoints change, ask before running `npm run openapi-ts` in the web project.
