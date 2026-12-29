#!/usr/bin/env bash
# Temporarily expose the running Vite dev server and API to the LAN for phone
# testing. Publishes cangrow.local via mDNS and proxies ports 80 and 8000.
#
# Usage: ./scripts/dev-lan.sh
# Environment overrides: CANGROW_DEV_PORT (5173), CANGROW_API_PORT (8000),
#                        CANGROW_LAN_PORT (80)
set -euo pipefail

DEV_PORT="${CANGROW_DEV_PORT:-5173}"
API_PORT="${CANGROW_API_PORT:-8000}"
LAN_PORT="${CANGROW_LAN_PORT:-80}"

if ! command -v socat >/dev/null 2>&1; then
  echo "error: socat is required to share the dev server" >&2
  exit 1
fi

if ! command -v avahi-publish >/dev/null 2>&1; then
  echo "error: avahi-publish is required to publish cangrow.local" >&2
  exit 1
fi

if ! (exec 3<>"/dev/tcp/127.0.0.1/$DEV_PORT") 2>/dev/null; then
  echo "error: nothing is listening on 127.0.0.1:$DEV_PORT" >&2
  echo "hint: start the web dev server first (e.g. ./scripts/dev.sh)" >&2
  exit 1
fi

if ! (exec 3<>"/dev/tcp/127.0.0.1/$API_PORT") 2>/dev/null; then
  echo "error: nothing is listening on 127.0.0.1:$API_PORT" >&2
  echo "hint: start the API first (e.g. ./scripts/dev.sh)" >&2
  exit 1
fi

LAN_IP="$(hostname -I 2>/dev/null | awk '{print $1}')"
if [[ -z "$LAN_IP" ]] && command -v ip >/dev/null 2>&1; then
  LAN_IP="$(ip -4 route get 1.1.1.1 2>/dev/null | awk '{for (i = 1; i <= NF; i++) if ($i == "src") print $(i + 1)}')"
fi
if [[ -z "$LAN_IP" ]]; then
  echo "error: could not determine this machine's LAN IP address" >&2
  exit 1
fi

if [[ "$LAN_PORT" == "80" ]]; then
  URL="http://cangrow.local"
  DIRECT_URL="http://$LAN_IP"
else
  URL="http://cangrow.local:$LAN_PORT"
  DIRECT_URL="http://$LAN_IP:$LAN_PORT"
fi

SOCAT_CMD=(socat)
if (( LAN_PORT < 1024 )) && (( EUID != 0 )); then
  SOCAT_CMD=(sudo socat)
  echo "Binding port $LAN_PORT requires sudo; you may be prompted for your password."
fi

FIREWALL_ADDED=()
if command -v firewall-cmd >/dev/null 2>&1 && firewall-cmd --state >/dev/null 2>&1; then
  for port in "$LAN_PORT" "$API_PORT"; do
    if ! firewall-cmd --query-port="$port/tcp" >/dev/null 2>&1; then
      sudo firewall-cmd --add-port="$port/tcp" >/dev/null
      FIREWALL_ADDED+=("$port")
    fi
  done
fi

AVAHI_PID=""
API_SOCAT_PID=""
cleanup() {
  for pid in "$API_SOCAT_PID" "$AVAHI_PID"; do
    if [[ -n "$pid" ]]; then
      kill "$pid" 2>/dev/null || true
      wait "$pid" 2>/dev/null || true
    fi
  done
  for port in "${FIREWALL_ADDED[@]}"; do
    if ! sudo -n firewall-cmd --remove-port="$port/tcp" >/dev/null 2>&1; then
      echo "warning: couldn't remove firewall rule for port $port/tcp" >&2
      echo "hint: run 'sudo firewall-cmd --remove-port=$port/tcp'" >&2
    fi
  done
}
trap cleanup EXIT INT TERM

avahi-publish -a -R cangrow.local "$LAN_IP" >/dev/null 2>&1 &
AVAHI_PID=$!
sleep 0.2
if ! kill -0 "$AVAHI_PID" 2>/dev/null; then
  echo "warning: could not publish cangrow.local via mDNS" >&2
  AVAHI_PID=""
fi

socat "TCP-LISTEN:$API_PORT,bind=$LAN_IP,fork,reuseaddr" "TCP:127.0.0.1:$API_PORT" &
API_SOCAT_PID=$!
sleep 0.1
if ! kill -0 "$API_SOCAT_PID" 2>/dev/null; then
  echo "error: could not expose the API on $LAN_IP:$API_PORT" >&2
  API_SOCAT_PID=""
  exit 1
fi

echo "Open this URL on your phone:"
echo "  $URL"
echo
echo "Direct IP fallback: $DIRECT_URL"
echo "Forwarding 0.0.0.0:$LAN_PORT -> 127.0.0.1:$DEV_PORT and $LAN_IP:$API_PORT -> 127.0.0.1:$API_PORT."
echo "Press Ctrl+C to stop."

"${SOCAT_CMD[@]}" "TCP-LISTEN:$LAN_PORT,bind=0.0.0.0,fork,reuseaddr" "TCP:127.0.0.1:$DEV_PORT"
