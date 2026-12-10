#!/bin/bash
# Setup Linux Nodes (node-a, node-b, node-c, node-d, node-f) for WAQF Cluster.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
DRY_RUN=0

usage() {
  cat <<'EOF'
Usage: ./scripts/setup-node.sh <node-a|node-b|node-c|node-d|node-f> [--dry-run]

Notes:
  - Untuk Node E (macOS Apple M4), gunakan ./node-e/setup-macos.sh
EOF
}

if [ $# -lt 1 ]; then
  usage >&2
  exit 1
fi

NODE_NAME=""
while [ $# -gt 0 ]; do
  case "$1" in
    node-a|node-b|node-c|node-d|node-f)
      NODE_NAME="$1"
      shift
      ;;
    --dry-run)
      DRY_RUN=1
      shift
      ;;
    --help|-h)
      usage
      exit 0
      ;;
    *)
      echo "Argumen tidak dikenal: $1" >&2
      usage >&2
      exit 1
      ;;
  esac
done

if [ -z "$NODE_NAME" ]; then
  usage >&2
  exit 1
fi

run_cmd() {
  if [ "$DRY_RUN" -eq 1 ]; then
    echo "[DRY-RUN] $*"
  else
    eval "$*"
  fi
}

echo "=== WAQF Node Setup: ${NODE_NAME} (dry_run=${DRY_RUN}) ==="

if [ ! -f "${REPO_ROOT}/.env" ]; then
  echo "Menginisialisasi .env dari shared/env.example..."
  run_cmd "cp '${REPO_ROOT}/shared/env.example' '${REPO_ROOT}/.env'"
else
  echo ".env sudah tersedia di ${REPO_ROOT}/.env"
fi

if ! command -v docker >/dev/null 2>&1; then
  echo "Memasang Docker Engine & Docker Compose plugin..."
  run_cmd "sudo apt-get update && sudo apt-get install -y docker.io docker-compose-v2 curl"
fi

if ! command -v tailscale >/dev/null 2>&1; then
  echo "Memasang Tailscale..."
  run_cmd "curl -fsSL https://tailscale.com/install.sh | sh && sudo tailscale up"
fi

if [ "$NODE_NAME" = "node-a" ]; then
  CRON_JOB="0 */6 * * * cd ${REPO_ROOT} && ./scripts/backup.sh >> /var/log/waqf-backup.log 2>&1"
  echo "Menjadwalkan backup PostgreSQL 6-jam sekali untuk Node A..."
  run_cmd "(crontab -l 2>/dev/null | grep -v 'scripts/backup.sh'; echo '${CRON_JOB}') | crontab -"
fi

if [ "$NODE_NAME" = "node-b" ]; then
  PRUNE_JOB="0 3 * * 0 docker system prune -af --filter 'until=168h' >> /var/log/waqf-prune.log 2>&1"
  echo "Menjadwalkan Docker prune mingguan untuk Node B (98GB SSD)..."
  run_cmd "(crontab -l 2>/dev/null | grep -v 'docker system prune'; echo '${PRUNE_JOB}') | crontab -"
fi

if [ "$NODE_NAME" = "node-f" ]; then
  echo "Node F menggunakan kiosk browser display."
  run_cmd "chmod +x '${REPO_ROOT}/node-f/dashboard/launch-kiosk.sh'"
  echo "Jalankan: ${REPO_ROOT}/node-f/dashboard/launch-kiosk.sh"
else
  echo "Menjalankan stack Docker Compose untuk ${NODE_NAME}..."
  run_cmd "cd '${REPO_ROOT}/${NODE_NAME}' && docker compose --env-file '${REPO_ROOT}/.env' up -d --build"
fi

echo "Setup ${NODE_NAME} selesai."
