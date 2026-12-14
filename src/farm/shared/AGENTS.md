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
- `models/environment.py` has no `environment_profile_id` in `EnvironmentCreate`,
  so a new Environment must be PATCHed to get a profile.
- `models/environment_target.py` stores a weekly band; `day` is 0 (Monday)
  through 6 (Sunday), and `kind` is `light`, `temperature`, or `humidity`.
- `models/node_rate.py` holds per-node firehose overrides keyed by
  `(kind, node_id)`; a missing row means the node inherits the system default.
  `kind` is a plain string (`environment`, `plant`), not an enum, so new node
  types need no schema change.
- `Plant` has no Patch schema at all.

## Time

Use milliseconds everywhere. Convert to seconds only in the frontend chart layer.
