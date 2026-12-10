#!/bin/bash
# WAQF Node A Backup Script (PostgreSQL waqf_erp & waqf_n8n + Odoo filestore)

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
DRY_RUN=0

if [ -f "${REPO_ROOT}/.env" ]; then
  set -a
  # shellcheck disable=SC1091
  source "${REPO_ROOT}/.env"
  set +a
fi

while [ $# -gt 0 ]; do
  case "$1" in
    --dry-run)
      DRY_RUN=1
      shift
      ;;
    --help|-h)
      echo "Usage: ./scripts/backup.sh [--dry-run]"
      exit 0
      ;;
    *)
      echo "Unknown option: $1" >&2
      exit 1
      ;;
  esac
done

TIMESTAMP="$(date -u '+%Y%m%d_%H%M%S')"
BACKUP_ROOT="${BACKUP_DIR:-${REPO_ROOT}/backups}"
TARGET_DIR="${BACKUP_ROOT}/${TIMESTAMP}"
RETENTION_DAYS="${BACKUP_RETENTION_DAYS:-7}"

POSTGRES_CONTAINER="${POSTGRES_CONTAINER:-waqf-postgres}"
PG_USER="${POSTGRES_USER:-odoo}"
ODOO_DB_NAME="${ODOO_DB:-waqf_erp}"
N8N_DB_NAME="${N8N_DB:-waqf_n8n}"

REMOTE_HOST="${BACKUP_REMOTE_HOST:-100.86.164.2}"
REMOTE_USER="${BACKUP_REMOTE_USER:-ridlo}"
REMOTE_PATH="${BACKUP_REMOTE_PATH:-/Users/ridlo/waqf-backups}"

run_cmd() {
  if [ "$DRY_RUN" -eq 1 ]; then
    echo "[DRY-RUN] $*"
  else
    eval "$*"
  fi
}

echo "=== WAQF Backup (${TIMESTAMP}, dry_run=${DRY_RUN}) ==="
run_cmd "mkdir -p '${TARGET_DIR}'"

echo "1. Dumping PostgreSQL database '${ODOO_DB_NAME}'..."
run_cmd "docker exec '${POSTGRES_CONTAINER}' pg_dump -U '${PG_USER}' -Fc '${ODOO_DB_NAME}' > '${TARGET_DIR}/${ODOO_DB_NAME}.dump'"

echo "2. Dumping PostgreSQL database '${N8N_DB_NAME}'..."
run_cmd "docker exec '${POSTGRES_CONTAINER}' pg_dump -U '${PG_USER}' -Fc '${N8N_DB_NAME}' > '${TARGET_DIR}/${N8N_DB_NAME}.dump'"

echo "3. Archiving Odoo filestore volume (jika tersedia)..."
run_cmd "docker run --rm -v node-a_odoo_data:/data:ro -v '${TARGET_DIR}:/backup' alpine tar czf /backup/odoo_filestore.tar.gz -C /data ."

echo "4. Generating SHA256 checksums..."
if [ "$DRY_RUN" -eq 1 ]; then
  echo "[DRY-RUN] (cd '${TARGET_DIR}' && sha256sum * > SHA256SUMS)"
else
  (cd "${TARGET_DIR}" && sha256sum ./* > SHA256SUMS)
fi

echo "5. Rotating backups older than ${RETENTION_DAYS} days..."
run_cmd "find '${BACKUP_ROOT}' -mindepth 1 -maxdepth 1 -type d -mtime '+${RETENTION_DAYS}' -exec rm -rf {} +"

if [ -n "${REMOTE_HOST}" ] && command -v rsync >/dev/null 2>&1; then
  echo "6. Syncing backup ke Node E (${REMOTE_USER}@${REMOTE_HOST}:${REMOTE_PATH})..."
  run_cmd "rsync -avz --delete '${TARGET_DIR}/' '${REMOTE_USER}@${REMOTE_HOST}:${REMOTE_PATH}/${TIMESTAMP}/'"
else
  echo "6. Lewati rsync remote (rsync tidak terpasang atau BACKUP_REMOTE_HOST kosong)."
fi

echo "Backup selesai di ${TARGET_DIR}."
