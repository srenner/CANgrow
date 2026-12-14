#!/usr/bin/env bash
# Launch the complete farm stack in one tmux session: api, service, and web.
# Starts a local mosquitto too when nothing is listening on port 1883.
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

# The service publishes to MQTT by default. Reuse a broker already listening;
# otherwise start a local mosquitto in its own window. Skipped entirely when
# CANGROW_MQTT_ENABLED is false, because then the service posts over HTTP.
MQTT_DISABLED=0
case "${CANGROW_MQTT_ENABLED:-}" in
  0|false|False|FALSE|no|off) MQTT_DISABLED=1 ;;
esac

BROKER_RUNNING=0
if (exec 3<>/dev/tcp/127.0.0.1/1883) 2>/dev/null; then
  BROKER_RUNNING=1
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

if [[ "$MQTT_DISABLED" -eq 1 ]]; then
  echo "CANGROW_MQTT_ENABLED is false: service posts to the API, no broker started."
elif [[ "$BROKER_RUNNING" -eq 0 ]]; then
  if command -v mosquitto >/dev/null 2>&1; then
    tmux new-window -t "$SESSION" -n mqtt 'mosquitto -v'
    tmux set-option -w -t "$SESSION:mqtt" remain-on-exit on
  else
    echo "warning: no broker on localhost:1883 and mosquitto is not installed" >&2
    echo "hint: set CANGROW_MQTT_ENABLED=false to run without MQTT" >&2
  fi
fi

# Keep crashed processes visible instead of closing their window.
for window in api service web; do
  tmux set-option -w -t "$SESSION:$window" remain-on-exit on
done
tmux select-window -t "$SESSION:api"
exec tmux attach -t "$SESSION"
