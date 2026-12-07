#!/usr/bin/env bash
# WAQF Cluster Backup Script (Node A PostgreSQL + Odoo Filestore -> Node E)
# Recommended cron on Node A (every 6 hours):
#   0 */6 * * * /opt/waqf/scripts/backup.sh >> /var/log/waqf-backup.log 2>&1
# Usage: ./scripts/backup.sh [--dry-run] [--no-remote]

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

if [ -f "${REPO_ROOT}/.env" ]; then
  set -a
  # shellcheck disable=SC1091
  source "${REPO_ROOT}/.env"
  set +a
fi

POSTGRES_USER="${POSTGRES_USER:-waqf}"
POSTGRES_DB="${POSTGRES_DB:-waqf_erp}"
N8N_DB="${N8N_DB:-n8n}"
POSTGRES_CONTAINER="${POSTGRES_CONTAINER:-waqf-postgres}"
ODOO_CONTAINER="${ODOO_CONTAINER:-waqf-odoo}"

BACKUP_DIR="${BACKUP_DIR:-/var/backups/waqf}"
BACKUP_RETENTION_DAYS="${BACKUP_RETENTION_DAYS:-14}"
BACKUP_REMOTE_HOST="${BACKUP_REMOTE_HOST:-macbook-pro}"
BACKUP_REMOTE_USER="${BACKUP_REMOTE_USER:-ridlo}"
BACKUP_REMOTE_DIR="${BACKUP_REMOTE_DIR:-/Users/ridlo/waqf-backups}"

DRY_RUN=false
NO_REMOTE=false

usage() {
  cat <<EOF
Usage: $0 [--dry-run] [--no-remote] [-h|--help]
  --dry-run    Print planned backup commands without executing
  --no-remote  Skip rsync replication to Node E (${BACKUP_REMOTE_HOST})
EOF
}

for arg in "$@"; do
  case "$arg" in
    --dry-run)   DRY_RUN=true ;;
    --no-remote) NO_REMOTE=true ;;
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

TIMESTAMP="$(date -u '+%Y%m%dT%H%M%SZ')"
TARGET_DIR="${BACKUP_DIR}/${TIMESTAMP}"

if [ "${DRY_RUN}" = "true" ]; then
  echo "[backup] Dry run mode"
  echo "  Target dir : ${TARGET_DIR}"
  echo "  [dry-run] mkdir -p ${TARGET_DIR}"
  echo "  [dry-run] docker exec ${POSTGRES_CONTAINER} pg_dump -U ${POSTGRES_USER} -Fc ${POSTGRES_DB} > ${TARGET_DIR}/${POSTGRES_DB}.dump"
  echo "  [dry-run] docker exec ${POSTGRES_CONTAINER} pg_dump -U ${POSTGRES_USER} -Fc ${N8N_DB} > ${TARGET_DIR}/${N8N_DB}.dump"
  echo "  [dry-run] docker run --rm --volumes-from ${ODOO_CONTAINER} -v ${TARGET_DIR}:/backup alpine tar czf /backup/odoo-filestore.tar.gz -C /var/lib/odoo ."
  echo "  [dry-run] sha256sum ${TARGET_DIR}/* > ${TARGET_DIR}/SHA256SUMS"
  echo "  [dry-run] find ${BACKUP_DIR} -mindepth 1 -maxdepth 1 -type d -mtime +${BACKUP_RETENTION_DAYS} -exec rm -rf {} +"
  if [ "${NO_REMOTE}" != "true" ]; then
    echo "  [dry-run] rsync -az ${BACKUP_DIR}/ ${BACKUP_REMOTE_USER}@${BACKUP_REMOTE_HOST}:${BACKUP_REMOTE_DIR}/"
  fi
  exit 0
fi

if ! command -v docker >/dev/null 2>&1; then
  echo "[backup] ERROR: docker CLI not found." >&2
  exit 1
fi

if ! docker ps --format '{{.Names}}' | grep -qx "${POSTGRES_CONTAINER}"; then
  echo "[backup] ERROR: PostgreSQL container '${POSTGRES_CONTAINER}' is not running." >&2
  exit 1
fi

mkdir -p "${TARGET_DIR}"

echo "[backup] Dumping PostgreSQL database '${POSTGRES_DB}'..."
docker exec "${POSTGRES_CONTAINER}" pg_dump -U "${POSTGRES_USER}" -Fc "${POSTGRES_DB}" > "${TARGET_DIR}/${POSTGRES_DB}.dump"

echo "[backup] Dumping PostgreSQL database '${N8N_DB}'..."
docker exec "${POSTGRES_CONTAINER}" pg_dump -U "${POSTGRES_USER}" -Fc "${N8N_DB}" > "${TARGET_DIR}/${N8N_DB}.dump"

if docker ps --format '{{.Names}}' | grep -qx "${ODOO_CONTAINER}"; then
  echo "[backup] Archiving Odoo filestore from '${ODOO_CONTAINER}'..."
  docker run --rm --volumes-from "${ODOO_CONTAINER}" -v "${TARGET_DIR}:/backup" \
    alpine tar czf /backup/odoo-filestore.tar.gz -C /var/lib/odoo .
else
  echo "[backup] WARNING: Odoo container '${ODOO_CONTAINER}' not running; skipping filestore archive."
fi

echo "[backup] Generating SHA256SUMS..."
(cd "${TARGET_DIR}" && sha256sum ./* > SHA256SUMS)

echo "[backup] Pruning local backups older than ${BACKUP_RETENTION_DAYS} days..."
find "${BACKUP_DIR}" -mindepth 1 -maxdepth 1 -type d -mtime "+${BACKUP_RETENTION_DAYS}" -exec rm -rf {} +

if [ "${NO_REMOTE}" != "true" ]; then
  if command -v rsync >/dev/null 2>&1; then
    echo "[backup] Replicating backups to ${BACKUP_REMOTE_USER}@${BACKUP_REMOTE_HOST}:${BACKUP_REMOTE_DIR}/..."
    rsync -az "${BACKUP_DIR}/" "${BACKUP_REMOTE_USER}@${BACKUP_REMOTE_HOST}:${BACKUP_REMOTE_DIR}/"
  else
    echo "[backup] WARNING: rsync not found; skipping remote replication." >&2
  fi
fi

echo "[backup] Completed successfully: ${TARGET_DIR}"
