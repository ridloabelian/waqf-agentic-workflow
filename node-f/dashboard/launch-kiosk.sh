#!/usr/bin/env bash
# Launch Node F Dashboard Display in fullscreen kiosk mode (Chuwi MiniBook)
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/../.." && pwd)"

if [ -f "${REPO_ROOT}/.env" ]; then
  set -a
  # shellcheck disable=SC1091
  source "${REPO_ROOT}/.env"
  set +a
fi

NODE_A_HOST="${NODE_A_HOST:-gmktec}"
NODE_E_HOST="${NODE_E_HOST:-macbook-pro}"
MODE="portal"
DRY_RUN=false

usage() {
  cat <<EOF
Usage: $0 [--grafana] [--dry-run] [-h|--help]
  --grafana  Open Grafana WAQF Cluster Overview directly in kiosk mode
  --dry-run  Print browser command and target URL without launching
EOF
}

for arg in "$@"; do
  case "$arg" in
    --grafana) MODE="grafana" ;;
    --dry-run) DRY_RUN=true ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "Unknown option: $arg" >&2
      usage >&2
      exit 1
      ;;
  esac
done

if [ "${MODE}" = "grafana" ]; then
  TARGET_URL="http://${NODE_A_HOST}:3000/d/waqf-cluster-overview?kiosk"
else
  TARGET_URL="file://${SCRIPT_DIR}/index.html?nodeA=${NODE_A_HOST}&nodeE=${NODE_E_HOST}"
fi

detect_browser() {
  for bin in chromium chromium-browser google-chrome firefox; do
    if command -v "${bin}" >/dev/null 2>&1; then
      echo "${bin}"
      return 0
    fi
  done
  return 1
}

BROWSER_BIN="$(detect_browser || true)"

if [ "${DRY_RUN}" = "true" ]; then
  echo "[node-f] Dry run mode"
  echo "  Target URL : ${TARGET_URL}"
  echo "  Browser    : ${BROWSER_BIN:-none-detected (would require chromium or firefox)}"
  exit 0
fi

if [ -z "${BROWSER_BIN}" ]; then
  echo "[node-f] ERROR: No supported browser found (chromium, chromium-browser, google-chrome, firefox)." >&2
  exit 1
fi

echo "[node-f] Launching ${BROWSER_BIN} -> ${TARGET_URL}"
case "${BROWSER_BIN}" in
  firefox)
    exec "${BROWSER_BIN}" --kiosk "${TARGET_URL}"
    ;;
  *)
    exec "${BROWSER_BIN}" \
      --kiosk \
      --noerrdialogs \
      --disable-infobars \
      --no-first-run \
      --check-for-update-interval=31536000 \
      "${TARGET_URL}"
    ;;
esac
