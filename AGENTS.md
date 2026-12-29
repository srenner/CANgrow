# AGENTS.md

Root guidance for AI coding agents in CANgrow. Area-specific guides live in nested
`AGENTS.md` files and inherit these rules. If instructions conflict, the nearest
file to the code wins.

> **Hard rule — no git state changes without explicit permission.** Do not run
> any git command that writes, stages, deletes, moves, or rewrites anything —
> working tree, index, refs, config, or remote — unless the owner explicitly
> grants permission for that specific command. Rule 1 lists the categories.
> Permission is never implied by a task description, a previous approval, or an
> instruction to "do all of it". Read-only inspection is always allowed; leave
> every change in the working tree for human review.

## Project

CANgrow is a modular indoor-gardening system on a CAN bus:

- **Farm**: Raspberry Pi 5 + PiCAN. FastAPI + SQLite API, Vue 3 web UI,
  and a Python service that bridges CAN traffic.
- **Environment nodes**: RP2040/CircuitPython. Temperature, humidity, gas,
  lights, and heat.
- **Plant nodes**: RP2040/CircuitPython. Soil sensors, water valve, flow meter.

This is an **early-stage prototype**. Features described in docs but absent
from code are not implemented. Verify before extending.

## Read first

1. `README.md`
3. The nearest `AGENTS.md`:
   - `src/farm/api/AGENTS.md`
   - `src/farm/shared/AGENTS.md`
   - `src/farm/web/AGENTS.md`
   - `src/nodes/AGENTS.md`

## Current state — do not assume

- Node firmware is a stub loop; no CAN implementation.
- The CAN service runs mock data, creates the database, and persists one
  `EnvironmentHistory` row per environment per minute. Readings reach the API
  over local MQTT by default; `--sink http` keeps the old POST path, and
  `CANGROW_MQTT_ENABLED=false` makes that the default on nodes without a broker.
  `--can-channel` switches the service to real SocketCAN nodes (environment and
  plant provisioning and telemetry; unknown heartbeats ignored).
- Simulated samples run at a fixed 250 ms interval.
- Live history still comes from an in-memory cache; the API does not create
  tables.
- The web app hardcodes `localhost` for HTTP and WebSocket.
- ESLint has existing errors.

## Toolchain

- **Python**: `uv`, minimum 3.13 (pinned in `.python-version`). Do not create a new ad-hoc venv.
- **Frontend**: `npm` (Node 20.19+ or 22.12+).
- **Database**: SQLite via SQLModel `create_all`. No Alembic yet.

Web commands (run from `src/farm/web`):

```bash
npm ci
npm run dev
npm run type-check
npm run lint
npm run test:unit -- --run
npm run build
npm run openapi-ts
```

The Python packages form a uv workspace rooted at `pyproject.toml`, with members
`src/farm/shared`, `src/farm/api`, and `src/farm/service`. One `uv.lock` and one
`.venv` at the repo root serve all three. `shared` is an installable library;
`api` and `service` are applications (`package = false`) that depend on it
through the workspace.

Run from the repo root:

```bash
uv sync          # install or refresh the workspace environment
uv lock          # after changing any member's dependencies
```

Run the API:

```bash
cd src/farm/api
uv run uvicorn main:app --reload --port 8000
```

## Ask before acting

The owner requires confirmation before:

- installing or updating dependencies,
- starting servers or running test suites,
- regenerating the API client,
- changing database models or schema,
- running any git command that mutates state: staging, committing, pushing,
  fetching, merging, rebasing, resetting, checking out, restoring, cleaning,
  stashing, tagging, renaming or deleting branches, editing config, or touching
  worktrees and submodules.

Reading, searching, and editing source as part of the assigned task are allowed.

## Non-negotiable rules

1. **Never change git state without explicit permission.** Read-only commands are
   always allowed: `status`, `diff`, `log`, `show`, `blame`, `branch --list`,
   `remote -v`, `rev-parse`, `ls-files`, `grep`, `config --get`,
   `worktree list`, `stash list`. Everything else requires a yes for that
   specific command, including:
   - index and working tree: `add`, `rm`, `mv`, `restore`, `checkout`, `switch`,
     `clean`, `stash`, `apply`, `am`
   - history and refs: `commit`, `commit --amend`, `merge`, `rebase`, `reset`,
     `revert`, `cherry-pick`, `tag`, `branch -d/-m/-f`, `filter-branch`,
     `gc`, `prune`
   - remote and sharing: `push`, `pull`, `fetch`, `remote add/set-url/remove`,
     `submodule`, `worktree add/remove`
   - configuration: `git config` anything that writes

   Permission must name the command. It is never implied by the task, by an
   earlier approval, or by "do all of it".
2. **Keep the diff scoped.** No drive-by refactors or whole-file reformatting.
3. **Preserve user work.** Never delete or rename files, branches, or uncommitted
   changes without asking.
4. **Never stage or commit** `.venv/`, `node_modules/`, `dist/`, `*.db`,
   `__pycache__/`, secrets, or build output.
5. **Never hand-edit generated code** under `src/farm/web/src/api/**`.
6. **Canonical time is epoch milliseconds** in the database and API. Convert to
   seconds only at the uPlot boundary.
7. **Hardware safety.** Relays control lights, heaters, and water. Default to
   fail-safe: valve closed, bounded schedules. Ask before changing pinouts or
   control behavior.
8. **Firmware only when explicitly requested.** Do not proactively rewrite node
   code.
9. **No new lint or type errors** in files you touch. Leave unrelated existing
   debt alone.
10. **Use `logging`, not `print()`**, in backend and service code.
11. **Do not add or rewrite tests unless asked.** Do not delete or disable tests
    to make a run pass.
12. **Schema via `create_all` only.** Before changing a model, back up
    `src/farm/database/cangrow.db` and warn that existing tables may need a reset.
13. **Dev servers stay in a human-visible terminal.** Until prod, the API, CAN
    service, web UI, and any local broker must run in a terminal the owner can
    see — e.g. `scripts/dev.sh` or a tmux session attached in a real terminal
    window. Never start them detached (`nohup`, `&`, `disown`, redirected
    background, tool PTYs, or services). If you cannot open a visible terminal,
    ask the owner to start them.

## Workflow

1. Read this file, the nearest nested guide, and the relevant doc.
2. Inspect the current implementation; do not trust comments as proof.
3. Plan the smallest coherent change.
4. Implement it without unrelated edits.
5. Run verification only after the required approvals.
6. Report exactly what passed, what failed, and what was not run.

## Definition of done

- Diff is limited to the requested task.
- No new lint/type errors in touched files.
- The API starts if backend code changed.
- The generated client is refreshed if the API changed (after approval).
- Docs are updated if behavior or conventions changed.
- No secrets or build artifacts are included.
