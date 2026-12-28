#!/usr/bin/env bash
# Launch the complete farm stack in one tmux session: api, service, and web.
# Starts a local mosquitto too when nothing is listening on port 1883.
#
# Usage: ./scripts/dev.sh [--restart] [--can-channel IFACE] [ENVIRONMENT_ID ...]
#        CANGROW_ENVIRONMENTS="1 2" ./scripts/dev.sh
#
# Examples:
#   ./scripts/dev.sh 1 2                     # simulate environments 1 and 2
#   ./scripts/dev.sh --can-channel can0      # bridge real SocketCAN interface
#   ./scripts/dev.sh --restart --can-channel can0
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SESSION="${CANGROW_SESSION:-cangrow}"

usage() {
  cat <<EOF
Usage: ./scripts/dev.sh [--restart] [--can-channel IFACE] [ENVIRONMENT_ID ...]

Starts api, service, and web in the '$SESSION' tmux session, plus a local
mosquitto window when no broker is listening on port 1883.

Options:
  --can-channel IFACE   bridge a real SocketCAN interface (e.g. can0) instead
                        of simulating environments
  --restart             recreate the tmux session if it already exists
  -h, --help            show this help

Simulation examples:
  ./scripts/dev.sh 1 2
  CANGROW_ENVIRONMENTS="1 2" ./scripts/dev.sh

CAN examples:
  ./scripts/dev.sh --can-channel can0
  ./scripts/dev.sh --restart --can-channel can0
EOF
}

RESTART=0
CAN_CHANNEL=""
ENV_ARGS=()
while [[ $# -gt 0 ]]; do
  case "$1" in
    --restart)
      RESTART=1
      shift
      ;;
    --can-channel)
      if [[ $# -lt 2 || -z "$2" ]]; then
        echo "error: --can-channel needs an interface name (e.g. can0)" >&2
        exit 2
      fi
      CAN_CHANNEL="$2"
      shift 2
      ;;
    --can-channel=*)
      CAN_CHANNEL="${1#*=}"
      if [[ -z "$CAN_CHANNEL" ]]; then
        echo "error: --can-channel needs an interface name (e.g. can0)" >&2
        exit 2
      fi
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    --)
      shift
      ENV_ARGS+=("$@")
      break
      ;;
    -*)
      echo "error: unknown option: $1" >&2
      echo "Run './scripts/dev.sh --help' for usage." >&2
      exit 2
      ;;
    *)
      ENV_ARGS+=("$1")
      shift
      ;;
  esac
done

if [[ -n "$CAN_CHANNEL" && ! "$CAN_CHANNEL" =~ ^[A-Za-z0-9_.:-]+$ ]]; then
  echo "error: invalid CAN interface name: $CAN_CHANNEL" >&2
  exit 2
fi

if [[ -n "$CAN_CHANNEL" && ${#ENV_ARGS[@]} -gt 0 ]]; then
  echo "error: environment ids only apply to simulation mode" >&2
  exit 2
fi

if [[ -n "$CAN_CHANNEL" ]]; then
  if [[ ! -e "/sys/class/net/$CAN_CHANNEL" ]]; then
    echo "error: CAN interface '$CAN_CHANNEL' not found." >&2
    echo "hint: check 'ip -br link' and that the USB-CAN adapter is connected." >&2
    exit 1
  fi
  OPERSTATE="$(cat "/sys/class/net/$CAN_CHANNEL/operstate" 2>/dev/null || true)"
  if [[ "$OPERSTATE" != "up" ]]; then
    echo "warning: CAN interface '$CAN_CHANNEL' is ${OPERSTATE:-unknown}." >&2
    echo "hint: sudo ip link set $CAN_CHANNEL type can bitrate 500000 && sudo ip link set $CAN_CHANNEL up" >&2
  fi
fi

if [[ ${#ENV_ARGS[@]} -gt 0 ]]; then
  SERVICE_ENVIRONMENTS="${ENV_ARGS[*]}"
else
  SERVICE_ENVIRONMENTS="${CANGROW_ENVIRONMENTS:-1}"
fi
if [[ -n "$CAN_CHANNEL" ]]; then
  SERVICE_ARGS="--can-channel $CAN_CHANNEL"
else
  SERVICE_ARGS="$SERVICE_ENVIRONMENTS"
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

attach_session() {
  if [[ -t 0 && -t 1 ]]; then
    exec tmux attach -t "$SESSION"
  fi
  if command -v ptyxis >/dev/null 2>&1 && [[ -n "${WAYLAND_DISPLAY:-}${DISPLAY:-}" ]]; then
    ptyxis --new-window -- tmux attach -t "$SESSION" >/dev/null 2>&1 &
    echo "Opened tmux session '$SESSION' in a new terminal window."
    return 0
  fi
  echo "Session '$SESSION' is running. Attach with: tmux attach -t $SESSION"
}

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
    attach_session
    exit 0
  fi
fi

tmux new-session -d -s "$SESSION" -n api -c "$ROOT/src/farm/api" \
  'uv run uvicorn main:app --reload --port 8000'
tmux new-window -t "$SESSION" -n service -c "$ROOT/src/farm/service" \
  "uv run python service.py $SERVICE_ARGS"
tmux new-window -t "$SESSION" -n web -c "$ROOT/src/farm/web" \
  'npm run dev -- --host 127.0.0.1'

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
attach_session
