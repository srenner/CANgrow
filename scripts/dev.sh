#!/usr/bin/env bash
# Launch the complete farm stack in one tmux session: api, service, and web.
#
# Usage: ./scripts/dev.sh [--restart] [ENVIRONMENT_ID ...]
#        CANGROW_ENVIRONMENTS="1 2" ./scripts/dev.sh
#
# Examples:
#   ./scripts/dev.sh 1 2           # simulate environments 1 and 2
#   ./scripts/dev.sh --restart 1 2 # recreate a stale session first
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SESSION="${CANGROW_SESSION:-cangrow}"

RESTART=0
ENV_ARGS=()
for arg in "$@"; do
  case "$arg" in
    --restart) RESTART=1 ;;
    *) ENV_ARGS+=("$arg") ;;
  esac
done

if [[ ${#ENV_ARGS[@]} -gt 0 ]]; then
  SERVICE_ENVIRONMENTS="${ENV_ARGS[*]}"
else
  SERVICE_ENVIRONMENTS="${CANGROW_ENVIRONMENTS:-1}"
fi

if ! command -v tmux >/dev/null 2>&1; then
  echo "error: tmux is required to run the dev stack" >&2
  exit 1
fi

if [[ "$RESTART" -eq 1 && -n "${TMUX:-}" ]]; then
  CURRENT_SESSION="$(tmux display-message -p '#S' 2>/dev/null || true)"
  if [[ "$CURRENT_SESSION" == "$SESSION" ]]; then
    echo "error: run --restart from outside the '$SESSION' tmux session" >&2
    exit 1
  fi
fi

if tmux has-session -t "$SESSION" 2>/dev/null; then
  if [[ "$RESTART" -eq 1 ]]; then
    tmux kill-session -t "$SESSION"
  else
    echo "Session '$SESSION' already exists; attaching."
    echo "Use './scripts/dev.sh --restart' to recreate it."
    exec tmux attach -t "$SESSION"
  fi
fi

tmux new-session -d -s "$SESSION" -n api -c "$ROOT/src/farm/api" \
  'uv run uvicorn main:app --reload --port 8000'
tmux new-window -t "$SESSION" -n service -c "$ROOT/src/farm/service" \
  "uv run python service.py $SERVICE_ENVIRONMENTS"
tmux new-window -t "$SESSION" -n web -c "$ROOT/src/farm/web" \
  'npm run dev'

# Keep crashed processes visible instead of closing their window.
for window in api service web; do
  tmux set-option -w -t "$SESSION:$window" remain-on-exit on
done
tmux select-window -t "$SESSION:api"
exec tmux attach -t "$SESSION"
