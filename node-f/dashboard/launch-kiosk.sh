#!/bin/bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
NODE_A_HOST="${NODE_A_HOST:-100.101.211.85}"
GRAFANA_URL="${GRAFANA_URL:-http://${NODE_A_HOST}:3000}"
WALL_URL="${WALL_URL:-file://${SCRIPT_DIR}/index.html}"

BROWSER_BIN=""
for candidate in chromium chromium-browser google-chrome firefox; do
  if command -v "$candidate" >/dev/null 2>&1; then
    BROWSER_BIN="$candidate"
    break
  fi
done

if [ -z "$BROWSER_BIN" ]; then
  echo "Browser tidak ditemukan. Pasang chromium atau firefox terlebih dahulu."
  exit 1
fi

echo "Membuka Node F Kiosk Display: $WALL_URL & $GRAFANA_URL"
if [[ "$BROWSER_BIN" == "firefox" ]]; then
  exec "$BROWSER_BIN" --kiosk "$WALL_URL" "$GRAFANA_URL"
else
  exec "$BROWSER_BIN" --kiosk --noerrdialogs --disable-infobars "$WALL_URL" "$GRAFANA_URL"
fi
