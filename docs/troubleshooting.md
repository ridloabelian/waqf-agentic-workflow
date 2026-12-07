# WAQF Cluster Troubleshooting Guide

## 1. Node B (`rog`) — 98 GB SSD Disk Full

**Symptoms:** `no space left on device`, Docker image pull failures, or `./node-b/ollama/pull-models.sh` aborting with `< 15 GB` free.

**Fixes:**
1. Inspect Docker disk usage and prune dangling layers/containers older than 7 days:
   ```bash
   docker system df
   docker system prune -af --filter "until=168h"
   ```
2. Verify the weekly prune cron installed by `./scripts/setup-node.sh node-b` is active (`crontab -l`).
3. Verify Promtail is shipping logs to Node A Loki rather than accumulating large local logs:
   ```bash
   docker logs --tail 50 waqf-promtail
   curl -s http://gmktec:3100/ready
   ```
4. Keep only light quantized models on Node B (`qwen2.5:7b`, `phi4-mini`); remove unused models via `docker exec waqf-ollama-penerimaan ollama rm <model>`.

---

## 2. Node C (`msi`) — 8 GB RAM Out-of-Memory (OOM)

**Symptoms:** `waqf-penjagaan-agent` restarting (`Exit 137`), host swap thrashing.

**Fixes:**
1. Confirm `WAQF_MODE=lightweight`, `HERMES_FEATURES=text-only,no-embeddings`, and `mem_limit: 4g` are intact in `node-c/docker-compose.yml`.
2. Verify no Ollama container or embedding service was started locally on Node C (`docker ps`).
3. Ensure `OPENAI_BASE_URL` points to Node E (`http://macbook-pro:20128/v1`).

---

## 3. Node D (`zenbook`) — Slow Inference or CPU Throttling

**Symptoms:** n8n HTTP requests to `zenbook:11434` time out (`60000ms` exceeded).

**Fixes:**
1. Confirm `OLLAMA_NUM_PARALLEL=1` and `OLLAMA_MAX_LOADED_MODELS=1` are set in `node-d/docker-compose.yml` so the low-power `i7-8565U` does not thrash multiple models in memory.
2. Pre-warm the model or switch `NODE_D_MODEL` to `qwen2.5:7b` (faster than `phi4` on CPU-only inference).

---

## 4. Node E (`macbook-pro`) — Containers Cannot Reach Native Ollama

**Symptoms:** `waqf-9router` logs `ECONNREFUSED` when calling `http://host.docker.internal:11434/v1`.

**Fixes:**
1. Native macOS Ollama defaults to `127.0.0.1:11434`. Bind it to `0.0.0.0:11434` so both Docker containers (`host.docker.internal`) and Tailscale peers can connect:
   ```bash
   launchctl setenv OLLAMA_HOST "0.0.0.0:11434"
   # Restart Ollama app / process, then verify:
   lsof -iTCP:11434 -sTCP:LISTEN
   ```
2. Inside OrbStack/Docker Desktop, test from the `waqf-9router` container:
   ```bash
   docker exec waqf-9router wget -qO- http://host.docker.internal:11434/api/tags
   ```

---

## 5. Docker Containers Cannot Resolve Tailscale MagicDNS (`gmktec`, `rog`, `msi`, `zenbook`, `macbook-pro`)

**Symptoms:** Prometheus targets show `lookup rog: server misbehaving`, or Promtail fails pushing to `http://gmktec:3100`.

**Cause:** Docker bridge networks forward DNS queries from the host's `/etc/resolv.conf`, or fall back to `8.8.8.8` when the host uses `127.0.0.53` (`systemd-resolved`).

**Fixes:**
1. Verify MagicDNS works on the Linux host itself: `tailscale status` and `getent hosts rog`.
2. Add Tailscale's MagicDNS resolver (`100.100.100.100`) to `/etc/docker/daemon.json` on Linux nodes (keeping a public fallback) and restart Docker:
   ```json
   {
     "dns": ["100.100.100.100", "1.1.1.1"]
   }
   ```
   ```bash
   sudo systemctl restart docker
   ```

---

## 6. Mosquitto 2.x Connection Refused (Node C)

**Symptoms:** IoT sensors or `nc -zv msi 1883` fail with connection refused.

**Fixes:**
1. Mosquitto 2.x rejects remote connections unless an explicit `listener 1883 0.0.0.0` is configured. Verify [`node-c/mosquitto/config/mosquitto.conf`](../node-c/mosquitto/config/mosquitto.conf) is mounted into `/mosquitto/config/mosquitto.conf`.
2. Inspect broker logs: `docker logs --tail 50 waqf-mqtt`.

---

## 7. Odoo / n8n PostgreSQL Database Conflicts (Node A)

**Symptoms:** `n8n` fails migrations or Odoo throws schema errors when both pointed to `waqf_erp`.

**Fixes:**
1. Ensure `n8n` uses `DB_POSTGRESDB_DATABASE: ${N8N_DB:-n8n}` while Odoo uses `waqf_erp`.
2. Note that PostgreSQL's `/docker-entrypoint-initdb.d/` scripts only run when `postgres_data` is freshly initialized. On an **already-initialized** volume, create the `n8n` database manually once:
   ```bash
   docker exec -e POSTGRES_USER=waqf -e POSTGRES_DB=waqf_erp -e N8N_DB=n8n \
     waqf-postgres /docker-entrypoint-initdb.d/01-init-databases.sh
   docker compose -f node-a/docker-compose.yml up -d n8n
   ```

---

## 8. Node F (`chuwi`) — Kiosk Browser Fails or Dashboard Shows Stale Host

**Fixes:**
1. Pass updated hosts via query parameters (`?nodeA=gmktec&nodeE=macbook-pro`) or edit the host inputs at the top of `node-f/dashboard/index.html` and click **Apply Hosts**.
2. On Fedora Wayland/X11, ensure `chromium` or `firefox` is installed (`sudo dnf install -y chromium`) before running `./node-f/dashboard/launch-kiosk.sh`.
