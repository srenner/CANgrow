# AGENTS.md — Shared package

Inherits `../../AGENTS.md`.

## Scope

The `cangrow-shared` package is the **contract** between the API, service, and
frontend. Model changes ripple into SQLite, the OpenAPI schema, and the generated
TypeScript client.

## Rules

- Keep the schema family: `X`, `XCreate`, `XPatch`, `XPublic`.
- Patch schemas must make every field optional.
- Use epoch milliseconds for all stored and transmitted timestamps.
- Keep `BaseTable` fields consistent: `created_at`, `updated_at`, `is_active`.
- Do not add database engines or session management here.
- Export new public models from `shared/__init__.py` and
  `shared/models/__init__.py`.
- Prefer additive changes. Tell the owner when a schema change may require a
  database reset.

## Known landmines

- `models/base_table.py` mixes seconds and milliseconds in `updated_at`.
- `live_cache.py` compares millisecond timestamps to a seconds cutoff, so entries
  never expire.
- `models/environment.py` makes `environment_profile_id` required in
  `EnvironmentPatch`.

## Time

Use milliseconds everywhere. Convert to seconds only in the frontend chart layer.
