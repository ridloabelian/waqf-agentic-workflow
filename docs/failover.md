# WAQF Cluster Failover & Recovery Runbooks

This document provides actionable cutover, verification, and failback procedures for all 6 nodes in the WAQF cluster.

## Summary Matrix

| Failed Node | Schemes Impacted | Failover Target | Target RTO | Target RPO | Primary Data Source |
|-------------|------------------|-----------------|------------|------------|---------------------|
| **A (`gmktec`)** | `SS.001 + SS.002` + ERP/n8n/Grafana | **E (`macbook-pro`)** | 30 min | 6 hours | Node E `rsync` PostgreSQL + Odoo backups |
| **B (`rog`)** | `SS.003 + SS.004` (Penerimaan) | **D (`zenbook`)** | 15 min | Stateless (Odoo DB) | Node A n8n env override (`NODE_B_HOST`) |
| **C (`msi`)** | `SS.005 + SS.006` (Penjagaan/MQTT) | **A (`gmktec`)** | 15 min | Minimal (MQTT retained) | Mosquitto container on Node A + Hermes profile |
| **D (`zenbook`)** | `SS.007 + SS.008` (Penyaluran) | **B (`rog`)** | 15 min | Stateless (Odoo DB) | Node A n8n env override (`NODE_D_HOST`) |
| **E (`macbook-pro`)** | `SS.009 + SS.010` + 9Router | **D (`zenbook`)** | 10 min | Stateless (Odoo DB) | Update `NODE_C_OPENAI_BASE_URL` / fallback |
| **F (`chuwi`)** | Dashboard Display | **Any Node Browser / VNC** | < 2 min | N/A | `http://gmktec:3000` or `node-f/dashboard/index.html` |

---

## 1. Failover A → E (Odoo ERP + PostgreSQL + n8n on MacBook Pro M4)

### Trigger
`gmktec` is offline on Tailscale (`tailscale ping gmktec` fails) and Odoo `:8069` / PostgreSQL `:5432` are unreachable for > 5 minutes.

### Cutover Steps (Run on Node E — `macbook-pro`)
1. Confirm latest replicated backup from [`scripts/backup.sh`](../scripts/backup.sh):
   ```bash
   LATEST_BACKUP=$(ls -1dt "${BACKUP_REMOTE_DIR:-$HOME/waqf-backups}"/20* | head -n 1)
   echo "Restoring from: $LATEST_BACKUP"
   (cd "$LATEST_BACKUP" && shasum -a 256 -c SHA256SUMS)
   ```
2. Start PostgreSQL + Odoo + n8n on Node E using the Node A compose definition (with `.env` copied):
   ```bash
   cd /opt/waqf
   docker compose -f node-a/docker-compose.yml up -d postgres
   ```
3. Restore `waqf_erp` and `n8n` databases into `waqf-postgres`:
   ```bash
   cat "$LATEST_BACKUP/waqf_erp.dump" | docker exec -i waqf-postgres pg_restore -U waqf -d waqf_erp --clean --if-exists
   cat "$LATEST_BACKUP/n8n.dump" | docker exec -i waqf-postgres pg_restore -U waqf -d n8n --clean --if-exists
   ```
4. Restore Odoo filestore and bring up remaining services:
   ```bash
   docker compose -f node-a/docker-compose.yml up -d odoo n8n prometheus loki grafana
   docker run --rm --volumes-from waqf-odoo -v "$LATEST_BACKUP:/backup:ro" alpine \
     tar xzf /backup/odoo-filestore.tar.gz -C /var/lib/odoo
   docker compose -f node-a/docker-compose.yml restart odoo
   ```
5. Update `NODE_A_HOST=macbook-pro` in `.env` on Nodes B, C, D, and F (or pass `?nodeA=macbook-pro` on Node F dashboard).

### Failback (E → A)
1. Stop `odoo` and `n8n` on Node E (`docker compose -f node-a/docker-compose.yml stop odoo n8n`) so no split-brain writes occur.
2. Run a fresh `pg_dump` on Node E and `pg_restore` back onto `gmktec`, then restore `NODE_A_HOST=gmktec` across `.env` files.

---

## 2. Failover B → D (Penerimaan Wakaf on ZenBook)

### Trigger
Node B (`rog`) is down or SSD is full.

### Cutover Steps
1. On **Node A (`gmktec`)**, redirect n8n intake verification requests to Node D by updating `.env`:
   ```bash
   NODE_B_HOST=zenbook
   NODE_B_MODEL=qwen2.5:7b
   ```
   Then recreate `n8n`:
   ```bash
   docker compose -f node-a/docker-compose.yml up -d n8n
   ```
2. Optionally launch the Node B Hermes agent profile on Node D (`node-d` host) pointing to `http://ollama:11434/v1` with `node-b/hermes/config` mounted.

### Failback
Restore `NODE_B_HOST=rog` in Node A `.env` and run `docker compose -f node-a/docker-compose.yml up -d n8n`.

---

## 3. Failover C → A (Penjagaan Aset & MQTT on GMKtec)

### Trigger
Node C (`msi`) is offline or hits RAM exhaustion.

### Cutover Steps
1. Start an emergency Mosquitto container on Node A (`gmktec`) using [`node-c/mosquitto/config/mosquitto.conf`](../node-c/mosquitto/config/mosquitto.conf):
   ```bash
   docker run -d --name waqf-mqtt-failover -p 1883:1883 -p 9001:9001 \
     -v /opt/waqf/node-c/mosquitto/config/mosquitto.conf:/mosquitto/config/mosquitto.conf:ro \
     eclipse-mosquitto:2
   ```
2. Point IoT publishers (or DNS/Tailscale CNAME) to `gmktec:1883`, and start `hermes-penjagaan` on Node A if automated triage is required.

### Failback
Stop `waqf-mqtt-failover` on Node A once `msi:1883` passes `nc -zv msi 1883`.

---

## 4. Failover D → B (Penyaluran Manfaat on ROG)

### Trigger
Node D (`zenbook`) is offline.

### Cutover Steps
1. Ensure `qwen2.5:7b` or `phi4` is available on Node B (`./node-b/ollama/pull-models.sh --full` if disk space allows).
2. On **Node A (`gmktec`)**, update `.env`:
   ```bash
   NODE_D_HOST=rog
   NODE_D_MODEL=qwen2.5:7b
   ```
   Recreate `n8n`:
   ```bash
   docker compose -f node-a/docker-compose.yml up -d n8n
   ```

### Failback
Restore `NODE_D_HOST=zenbook` and `NODE_D_MODEL=phi4` in Node A `.env` and recreate `n8n`.

---

## 5. Failover E → D (9Router / Primary LLM on ZenBook)

### Trigger
Node E (`macbook-pro`) is offline or sleeping on macOS.

### Cutover Steps
1. On **Node C (`msi`)** and **Node A (`gmktec`)**, switch `.env` inference endpoints to Node D's secondary Ollama:
   ```bash
   NODE_C_OPENAI_BASE_URL=http://zenbook:11434/v1
   NODE_C_MODEL=qwen2.5:7b
   ```
2. On Node A n8n, set `NODE_E_HOST=zenbook` or temporarily switch `SS.001+002` model requests to `:11434/v1/chat/completions` (or enable OpenRouter cloud fallback in n8n).

### Failback
Wake/restore `macbook-pro` (`ollama serve` + `docker compose -f node-e/docker-compose.yml up -d`) and revert `NODE_C_OPENAI_BASE_URL=http://macbook-pro:20128/v1`.

---

## 6. Failover F → Any Node (Dashboard Display)

Node F (`chuwi`) holds **no persistent state**. Open Grafana (`http://gmktec:3000`) or `node-f/dashboard/index.html` from any Tailscale-connected device browser (`macbook-pro`, `gmktec`, `zenbook`, or mobile client).
