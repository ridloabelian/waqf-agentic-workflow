#!/bin/bash
set -euo pipefail

N8N_DB_NAME="${N8N_DB:-n8n}"

echo "[init-databases] Ensuring dedicated database '${N8N_DB_NAME}' exists for n8n..."

psql -v ON_ERROR_STOP=1 \
  --username "${POSTGRES_USER}" \
  --dbname "${POSTGRES_DB}" \
  -v n8n_db="${N8N_DB_NAME}" \
  -v db_owner="${POSTGRES_USER}" <<'EOSQL'
SELECT 'CREATE DATABASE ' || quote_ident(:'n8n_db') || ' OWNER ' || quote_ident(:'db_owner')
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = :'n8n_db')\gexec
EOSQL

echo "[init-databases] Database initialization complete."
