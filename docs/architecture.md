# WAQF Cluster Architecture

## 1. Network Topology & Tailscale Mesh

All 6 WAQF nodes communicate exclusively over an encrypted **Tailscale WireGuard mesh** using **MagicDNS short hostnames** as primary addresses (with live Tailscale IPs tracked as reference):

| Node | MagicDNS Hostname | Live Tailscale IP | Hardware | OS | LSP BWI Schemes | Domain |
|------|-------------------|-------------------|----------|----|-----------------|--------|
| **A** | `gmktec` | `100.101.211.85` | GMKtec NucBox K8 Plus (Ryzen 7 8845HS, 12 GB RAM, 1 TB NVMe) | Linux | `SS.001 + SS.002` | Pengelolaan & Pengembangan |
| **B** | `rog` | `100.71.78.45` | ASUS ROG Strix GL504GM (i7-8750H, 16 GB RAM, GTX 1060, 98 GB SSD) | Ubuntu | `SS.003 + SS.004` | Penerimaan Wakaf |
| **C** | `msi` | `100.65.222.9` | MSI Bravo 15 A4DDR (Ryzen 7 4800H, 8 GB RAM, RX 5500M, 500 GB SSD) | Ubuntu | `SS.005 + SS.006` | Penjagaan Aset |
| **D** | `zenbook` | `100.115.177.88` | ZenBook 14 UX433FA (i7-8565U, 16 GB RAM, UHD 620, 512 GB NVMe) | Linux (Omarchy) | `SS.007 + SS.008` | Penyaluran Manfaat |
| **E** | `macbook-pro` | `100.86.164.2` | MacBook Pro M4 (Apple M4 ARM64, 16 GB Unified, 1.8 TB SSD) | macOS | `SS.009 + SS.010` | Keuangan & Pelaporan (Level 9) |
| **F** | `chuwi` | `100.109.244.60` | Chuwi MiniBook (Celeron J4125, 12 GB RAM, 75 GB SSD) | Linux (Fedora) | Display Only | Operations Portal & Grafana Kiosk |

> **Why MagicDNS?** Tailscale peer IPs can change when nodes are re-enrolled or migrated. Using MagicDNS hostnames (`NODE_A_HOST=gmktec`, etc.) in `.env` prevents broken webhooks and scrape targets across re-deployments.

```mermaid
flowchart LR
    F["Node F: chuwi (Display Kiosk)"] -->|Grafana :3000 / Portal| A["Node A: gmktec (Odoo + n8n + DB + Monitoring)"]
    B["Node B: rog (Hermes + Ollama Light + Promtail)"] -->|Verified Pledges| A
    B -->|Logs -> Loki :3100| A
    C["Node C: msi (Hermes Lightweight + Mosquitto IoT)"] -->|Incident Alerts| A
    C -->|LLM Inference :20128| E["Node E: macbook-pro (Ollama M4 + 9Router + Hermes L9)"]
    D["Node D: zenbook (Hermes + Ollama Secondary)"] -->|Distribution Audit| E
    A -->|n8n Orchestration| B
    A -->|n8n Orchestration| D
    A -->|n8n & 6h Backups| E
```

---

## 2. Service Port Matrix

| Port | Protocol | Service | Node | Purpose |
|------|----------|---------|------|---------|
| `5432` | TCP | PostgreSQL 16 | A (`gmktec`) | Primary RDBMS (`waqf_erp` and `n8n` databases) |
| `8069` | HTTP | Odoo 17 | A (`gmktec`) | Core Waqf ERP (`waqf_core`, `waqf_asset_management`, `waqf_distribution`, `l10n_id_waqf_psak112`) |
| `8072` | WebSocket | Odoo Gevent | A (`gmktec`) | Livechat / longpolling channel |
| `5678` | HTTP/WS | n8n | A (`gmktec`) | Workflow automation engine orchestrating SS.001–SS.010 |
| `3100` | HTTP | Grafana Loki 3 | A (`gmktec`) | Centralized log ingestion (Node B Promtail + cluster) |
| `9090` | HTTP | Prometheus | A (`gmktec`) | Time-series metrics scraper across Nodes A–D |
| `3000` | HTTP/WS | Grafana | A (`gmktec`) | Unified operational dashboards (displayed on Node F) |
| `9100` | HTTP | Node Exporter | A, B, C, D | Host CPU, RAM, and disk metrics |
| `11434` | HTTP | Ollama API | B, D, E | OpenAI-compatible local LLM inference (`/v1` & `/api/tags`) |
| `1883` | TCP | Mosquitto MQTT | C (`msi`) | IoT sensor & surveillance telemetry (`waqf/assets/#`) |
| `9001` | WebSocket | Mosquitto WS | C (`msi`) | Browser/dashboard MQTT over WebSockets |
| `20128` | HTTP | 9Router | E (`macbook-pro`) | Unified OpenAI-compatible routing & failover gateway |

---

## 3. PostgreSQL Database Isolation (Node A)

Odoo 17 and n8n share the PostgreSQL 16 instance on Node A (`waqf-postgres`) while remaining **strictly isolated at the database level**:
- `waqf_erp` (`POSTGRES_DB`): Owned by `${POSTGRES_USER}`, used exclusively by Odoo ERP.
- `n8n` (`N8N_DB`): Created idempotently on first container boot by [`node-a/postgres/init-databases.sh`](../node-a/postgres/init-databases.sh), used exclusively by n8n to prevent table or migration collisions with Odoo.

---

## 4. LLM Inference & 9Router Failover Hierarchy

Inference workloads respect hardware limits across the cluster:
1. **Primary (Node E — `macbook-pro`)**: Native macOS Ollama (`qwen2.5:14b`, `llama3.1:8b`) accelerated by Apple M4 GPU/Metal, exposed on `0.0.0.0:11434` and reached from containers via `host.docker.internal:11434`.
2. **Gateway (Node E — `9router:20128`)**: Routes requests across:
   - Priority 1: `ollama-node-e-m4` (`http://host.docker.internal:11434/v1`)
   - Priority 2: `ollama-node-d-zenbook` (`http://zenbook:11434/v1` — `phi4`, `qwen2.5:7b`)
   - Priority 3: `ollama-node-b-rog` (`http://rog:11434/v1` — `qwen2.5:7b`, `phi4-mini`)
   - Priority 4: `openrouter-fallback` (`https://openrouter.ai/api/v1` — optional when `OPENROUTER_API_KEY` is set)
3. **Lightweight Exception (Node C — `msi`)**: Because Node C has only **8 GB RAM**, no local Ollama or vector embeddings run on it. `waqf-penjagaan-agent` runs in text-only mode (`mem_limit: 4g`) and delegates inference to Node E `9router`.

---

## 5. Observability Pipeline

1. **Metrics**: `node-exporter` on Nodes A, B, C, and D exports host telemetry on `:9100`. Node A Prometheus scrapes local exporters plus `rog:9100`, `msi:9100`, and `zenbook:9100` every 30s.
2. **Logs**: Node B's 98 GB SSD constraint is mitigated by `promtail`, which ships logs over Tailscale to Node A Loki (`http://gmktec:3100/loki/api/v1/push`) with 168h retention enforced by Loki's compactor.
3. **Visualization**: Grafana provisions both `Prometheus` and `Loki` datasources and the `WAQF Cluster Overview (LSP BWI)` dashboard automatically on startup, highlighting Node C memory headroom and Node B root disk usage.

---

## 6. End-to-End LSP BWI Agentic Flow (`SS.001`–`SS.010`)

```mermaid
flowchart TD
    Wakif["Wakif / Donor Intake"] -->|"Webhook POST /webhook/waqf/intake"| N8N["Node A: n8n Orchestrator"]
    N8N -->|"SS.003+004 Screening & AIW Check"| NodeB["Node B: Hermes Penerimaan + Ollama"]
    NodeB -->|"Compliant Pledge"| Odoo["Node A: Odoo ERP (waqf_erp)"]
    IoT["Asset Sensors & CCTV"] -->|"MQTT :1883"| NodeC["Node C: Mosquitto + Hermes Penjagaan"]
    NodeC -->|"SS.005+006 Risk & Maintenance Alert"| Odoo
    N8N -->|"SS.001+002 Daily ROI & Portfolio"| NodeE["Node E: 9Router + Hermes Keuangan (L9)"]
    Odoo -->|"Net Yield & Mauquf Alaih Candidates"| N8N
    N8N -->|"SS.007+008 Eligibility & Impact"| NodeD["Node D: Hermes Penyaluran + Ollama"]
    NodeD -->|"Disbursement Audit Summary"| NodeE
    NodeE -->|"SS.009+010 PSAK 412 Statements & KPIs"| Dash["Node F: Grafana & Operations Portal"]
```
