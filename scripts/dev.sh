#!/usr/bin/env bash
# Launch the complete farm stack in one tmux session: api, service, and web.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SESSION="${CANGROW_SESSION:-cangrow}"

if ! command -v tmux >/dev/null 2>&1; then
  echo "error: tmux is required to run the dev stack" >&2
  exit 1
fi

if tmux has-session -t "$SESSION" 2>/dev/null; then
  echo "Session '$SESSION' already exists; attaching."
  exec tmux attach -t "$SESSION"
fi

tmux new-session -d -s "$SESSION" -n api -c "$ROOT/src/farm/api" \
  'uv run uvicorn main:app --reload --port 8000'
tmux new-window -t "$SESSION" -n service -c "$ROOT/src/farm/service" \
  'uv run python service.py'
tmux new-window -t "$SESSION" -n web -c "$ROOT/src/farm/web" \
  'npm run dev'

# Keep crashed processes visible instead of closing their window.
for window in api service web; do
  tmux set-option -w -t "$SESSION:$window" remain-on-exit on
done
tmux select-window -t "$SESSION:api"
exec tmux attach -t "$SESSION"
