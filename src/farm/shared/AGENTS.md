# AGENTS.md — Shared package

Inherits `../../AGENTS.md`.

## Scope

The `cangrow-shared` package is the **contract** between the API, service, and
frontend. Model changes ripple into SQLite, the OpenAPI schema, and the generated
TypeScript client.

## Rules

- Model the operations the API exposes: `X` (table), `XPublic` (read), plus
  `XCreate`/`XPatch` only when a route needs them.
- `XPatch` must make every field optional.
- Don't add unused schemas for symmetry.
- Use epoch milliseconds for all stored and transmitted timestamps.
- Keep `BaseTable` fields consistent: `created_at`, `updated_at`, `is_active`.
- Database engines and schema bootstrap live in `shared/db.py`; keep sessions
  in each application.
- Export new public models from `shared/__init__.py` and
  `shared/models/__init__.py`.
- Prefer additive changes. Tell the owner when a schema change may require a
  database reset.

## Known landmines

- `live_cache.py` prunes on item timestamps, which must be epoch milliseconds.
- `models/environment.py` stores the environment's `primary_crop_id`; set it
  with PATCH after the crop exists. The primary crop's current stage drives the
  environment's active targets.
- `models/crop_stage.py` stores stage schedules and weekly bands; `day` is 0
  (Monday) through 6 (Sunday), and `kind` is `light`, `temperature`, or
  `humidity`.
- `Plant` has no Patch schema at all.

## Time

Use milliseconds everywhere. Convert to seconds only in the frontend chart layer.
