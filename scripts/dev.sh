#!/usr/bin/env bash
# Launch the complete farm stack in one tmux session: api, service, and web.
# Starts a local mosquitto too when nothing is listening on port 1883.
#
# Usage: ./scripts/dev.sh [--restart] [--no-lan] [--can-channel IFACE | --simulate] [ENVIRONMENT_ID ...]
#        CANGROW_ENVIRONMENTS="1 2" ./scripts/dev.sh --simulate
#
# Examples:
#   ./scripts/dev.sh                         # bridge real SocketCAN can0 (default)
#   ./scripts/dev.sh --simulate 1 2          # simulate environments 1 and 2
#   ./scripts/dev.sh --can-channel can1      # bridge a different SocketCAN interface
#   ./scripts/dev.sh --restart
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SESSION="${CANGROW_SESSION:-cangrow}"

usage() {
  cat <<EOF
Usage: ./scripts/dev.sh [--restart] [--no-lan] [--can-channel IFACE | --simulate] [ENVIRONMENT_ID ...]

Starts api, service, and web in the '$SESSION' tmux session, plus a local
mosquitto window when no broker is listening on port 1883. Defaults to the
real SocketCAN interface can0.

Options:
  --can-channel IFACE   bridge a SocketCAN interface (default: can0)
  --simulate            simulate environments instead of using CAN
  --restart             recreate the tmux session if it already exists
  --no-lan              skip the cangrow.local LAN proxy window
  -h, --help            show this help

Simulation examples:
  ./scripts/dev.sh --simulate 1 2
  CANGROW_ENVIRONMENTS="1 2" ./scripts/dev.sh --simulate

CAN examples:
  ./scripts/dev.sh
  ./scripts/dev.sh --can-channel can1
  ./scripts/dev.sh --restart
EOF
}

RESTART=0
NO_LAN=0
CAN_CHANNEL="${CANGROW_CAN_CHANNEL:-can0}"
ENV_ARGS=()
while [[ $# -gt 0 ]]; do
  case "$1" in
    --restart)
      RESTART=1
      shift
      ;;
    --no-lan)
      NO_LAN=1
      shift
      ;;
    --simulate)
      CAN_CHANNEL=""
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
  echo "error: environment ids only apply to simulation mode (use --simulate)" >&2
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
    sleep 0.5
  else
    echo "Session '$SESSION' already exists; attaching."
    echo "Use './scripts/dev.sh --restart' to recreate it."
    attach_session
    exit 0
  fi
fi

LAN_PORT="${CANGROW_LAN_PORT:-80}"
LAN_IP="$(hostname -I 2>/dev/null | awk '{print $1}')"
if [[ -z "$LAN_IP" ]] && command -v ip >/dev/null 2>&1; then
  LAN_IP="$(ip -4 route get 1.1.1.1 2>/dev/null | awk '{for (i = 1; i <= NF; i++) if ($i == "src") print $(i + 1)}')"
fi

LAN_ENABLED=1
if [[ "$NO_LAN" -eq 1 ]]; then
  LAN_ENABLED=0
elif [[ -z "$LAN_IP" ]]; then
  echo "warning: could not determine LAN IP; cangrow.local will be unavailable" >&2
  LAN_ENABLED=0
elif ! command -v socat >/dev/null 2>&1; then
  echo "warning: socat is not installed; cangrow.local will be unavailable" >&2
  LAN_ENABLED=0
elif ! command -v avahi-publish >/dev/null 2>&1; then
  echo "warning: avahi-publish is not installed; cangrow.local will be unavailable" >&2
  LAN_ENABLED=0
fi

LAN_SOCAT_BIN=""
FIREWALL_ADDED=""
if [[ "$LAN_ENABLED" -eq 1 ]]; then
  LAN_SOCAT_BIN="$(command -v socat)"
  if (( LAN_PORT < 1024 )) && (( EUID != 0 )); then
    SOCAT_CACHE_DIR="$HOME/.cache/cangrow"
    mkdir -p "$SOCAT_CACHE_DIR"
    LAN_SOCAT_BIN="$SOCAT_CACHE_DIR/socat-lan"
    cp -f "$(command -v socat)" "$LAN_SOCAT_BIN"
    if ! sudo setcap cap_net_bind_service=+ep "$LAN_SOCAT_BIN"; then
      echo "warning: could not grant bind permission; cangrow.local will be unavailable" >&2
      rm -f "$LAN_SOCAT_BIN"
      LAN_SOCAT_BIN=""
      LAN_ENABLED=0
    fi
  fi
fi

if [[ "$LAN_ENABLED" -eq 1 ]] && command -v firewall-cmd >/dev/null 2>&1 && firewall-cmd --state >/dev/null 2>&1; then
  for port in "$LAN_PORT" 8000; do
    if ! firewall-cmd --query-port="$port/tcp" >/dev/null 2>&1; then
      if sudo firewall-cmd --add-port="$port/tcp" --timeout=43200 >/dev/null; then
        FIREWALL_ADDED+="${FIREWALL_ADDED:+ }$port"
      else
        echo "warning: could not open firewall port $port/tcp" >&2
      fi
    fi
  done
fi

tmux new-session -d -s "$SESSION" -n api -c "$ROOT/src/farm/api" \
  'uv run uvicorn main:app --reload --host 0.0.0.0 --port 8000'
tmux new-window -t "$SESSION" -n service -c "$ROOT/src/farm/service" \
  "uv run python service.py $SERVICE_ARGS"
tmux new-window -t "$SESSION" -n web -c "$ROOT/src/farm/web" \
  'npm run dev -- --host 127.0.0.1'

WINDOWS=(api service web)

if [[ "$LAN_ENABLED" -eq 1 ]]; then
  LAN_SCRIPT=$(cat <<'EOF'
set -u
LAN_IP="$1"
LAN_PORT="$2"
DEV_PORT="$3"
SOCAT_BIN="$4"
FIREWALL_PORTS="$5"
AVAHI_PID=""
SOCAT_PID=""
cleanup() {
  trap - EXIT INT TERM HUP
  if [[ -n "$SOCAT_PID" ]]; then
    kill "$SOCAT_PID" 2>/dev/null || true
    wait "$SOCAT_PID" 2>/dev/null || true
  fi
  if [[ -n "$AVAHI_PID" ]]; then
    kill "$AVAHI_PID" 2>/dev/null || true
    wait "$AVAHI_PID" 2>/dev/null || true
  fi
  for port in $FIREWALL_PORTS; do
    if ! sudo -n firewall-cmd --remove-port="$port/tcp" >/dev/null 2>&1; then
      echo "warning: couldn't remove firewall rule for port $port/tcp (auto-expires in 12h)" >&2
    fi
  done
  if [[ "$SOCAT_BIN" != "$(command -v socat)" ]]; then
    rm -f "$SOCAT_BIN"
  fi
}
trap cleanup EXIT INT TERM HUP
avahi-publish -a -R cangrow.local "$LAN_IP" >/dev/null 2>&1 &
AVAHI_PID=$!
"$SOCAT_BIN" "TCP-LISTEN:$LAN_PORT,bind=0.0.0.0,fork,reuseaddr" "TCP:127.0.0.1:$DEV_PORT" &
SOCAT_PID=$!
wait "$SOCAT_PID"
EOF
)
  printf -v LAN_CMD 'bash -c %q _ %q %q %q %q %q' \
    "$LAN_SCRIPT" "$LAN_IP" "$LAN_PORT" "5173" "$LAN_SOCAT_BIN" "$FIREWALL_ADDED"
  tmux new-window -t "$SESSION" -n lan -c "$ROOT" "$LAN_CMD"
  WINDOWS+=(lan)
fi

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
for window in "${WINDOWS[@]}"; do
  tmux set-option -w -t "$SESSION:$window" remain-on-exit on
done
if [[ "$LAN_ENABLED" -eq 1 ]]; then
  echo "LAN: http://cangrow.local (API: http://cangrow.local:8000)"
fi
tmux select-window -t "$SESSION:api"
attach_session
