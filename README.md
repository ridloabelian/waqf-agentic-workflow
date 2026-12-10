# WAQF — Waqf Agentic Workflow

> **W**akaf **A**gentic **W**orkflow  
> Orkestrasi multi-agen AI terdistribusi yang dipetakan ke **10 skema sertifikasi kompetensi nazhir LSP BWI (`SS.001`–`SS.010`)**, terintegrasi dengan **Odoo 19 PSAK 112/412** (`waqf-odoo-modules`), **N8N**, **9Router/Ollama**, dan jaringan mesh **Tailscale**.

---

## 📋 Architecture Overview

```
┌──────────────────────────────────────────────────────────────────────────┐
│                         WAQF AGENTIC WORKFLOW                            │
│                    (Tailscale Mesh Network — 6 Nodes)                    │
├──────────────────────────────────────────────────────────────────────────┤
│  NODE A (SS.001+002)     │  NODE B (SS.003+004)   │  NODE C (SS.005+006) │
│  PENGEMBANGAN (:8101)    │  PENERIMAAN (:8102)    │  PENJAGAAN (:8103)   │
│  • Odoo 19 (PSAK 112)    │  • Screening wakif     │  • Lightweight mode  │
│  • N8N (DB terpisah)     │  • Cegah unid. deposit │  • Text-only/no-emb  │
│  • Prometheus+Loki+Graf  │  • Ollama Light        │  • MQTT Mosquitto    │
├──────────────────────────┼────────────────────────┼──────────────────────┤
│  NODE D (SS.007+008)     │  NODE E (SS.009+010)   │  NODE F (Display)    │
│  PENYALURAN (:8104)      │  KEUANGAN LV9 (:8105)  │  KIOSK DISPLAY       │
│  • Screening mustahik    │  • Analisis M4 (9Rtr)  │  • Grafana & Wall    │
│  • Distribusi manfaat    │  • Hak Nazhir <= 10%   │  • Status Node A-E   │
│  • Ollama Secondary      │  • PSAK 112 + SHA-256  │  • Tailscale Linux   │
└──────────────────────────────────────────────────────────────────────────┘
```

---

## 🏛️ LSP BWI Certification Schemes

| # | Kode | Skema | Jenis | Level | Node | Domain | Odoo 19 Model |
|---|------|-------|-------|-------|------|--------|---------------|
| 1 | `SS.001` | **Perencanaan Pengelolaan & Pengembangan Harta Benda Wakaf** | Okupasi | 0 | **A** | Pengembangan | `waqf.asset` |
| 2 | `SS.002` | **Pelaksanaan Pengelolaan & Pengembangan Harta Benda Wakaf** | Klaster | 0 | **A** | Pengembangan | `waqf.asset` |
| 3 | `SS.003` | **Perencanaan Penerimaan Harta Benda Wakaf** | Okupasi | 0 | **B** | Penerimaan | `waqf.pledge`, `waqf.type` |
| 4 | `SS.004` | **Pelaksanaan Penerimaan Harta Benda Wakaf** | Okupasi | 0 | **B** | Penerimaan | `waqf.pledge`, `waqf.type` |
| 5 | `SS.005` | **Perencanaan Penjagaan Harta Benda Wakaf** | Klaster | — | **C** | Penjagaan | `waqf.asset`, `waqf.asset.inspection` |
| 6 | `SS.006` | **Pelaksanaan Penjagaan Harta Benda Wakaf** | Okupasi | 0 | **C** | Penjagaan | `waqf.asset`, `waqf.asset.inspection` |
| 7 | `SS.007` | **Perencanaan Penyaluran Manfaat & Hasil Pengembangan** | Klaster | — | **D** | Penyaluran | `waqf.distribution.program`, `waqf.beneficiary` |
| 8 | `SS.008` | **Pelaksanaan Penyaluran Manfaat & Hasil Pengembangan** | Okupasi | 0 | **D** | Penyaluran | `waqf.distribution`, `waqf.beneficiary` |
| 9 | `SS.009` | **Penyajian Informasi Kinerja Keuangan Lembaga Pengelola** | Klaster | 9 | **E** | Keuangan | `waqf.nazhir.share`, `waqf.psak112.report.wizard` |
| 10 | `SS.010` | **Penyusunan Laporan Keuangan Lembaga Pengelola** | Klaster | 9 | **E** | Keuangan | `waqf.nazhir.share`, `waqf.psak112.report.wizard` |

---

## 🖥️ Node Specifications & Tailscale Defaults

Seluruh IP Tailscale dapat di-override lewat `.env` (lihat [shared/env.example](shared/env.example)) atau MagicDNS tailnet Anda.

| Node | Hostname | Hardware | RAM | Storage | Default Tailscale IP | LSP BWI Role |
|------|----------|----------|-----|---------|----------------------|--------------|
| **A** | `gmktec` | GMKtec NucBox K8 Plus (Ryzen 7 8845HS) | 12 GB | NVMe 1 TB | `100.101.211.85` | `SS.001+002` — Pengelolaan & Pengembangan |
| **B** | `rog` | ASUS ROG Strix GL504GM (i7-8750H, GTX 1060) | 16 GB | SSD 98 GB | `100.71.78.45` | `SS.003+004` — Penerimaan Wakaf |
| **C** | `msi` | MSI Bravo 15 A4DDR (Ryzen 7 4800H) | 8 GB | SSD 500 GB | `100.65.222.9` | `SS.005+006` — Penjagaan Aset (Lightweight) |
| **D** | `zenbook` | ZenBook 14 UX433FA (i7-8565U) | 16 GB | NVMe 512 GB | `100.115.177.88` | `SS.007+008` — Penyaluran Manfaat |
| **E** | `macbook-pro` | MacBook Pro M4 (Apple M4 ARM64) | 16 GB | SSD 1.8 TB | `100.86.164.2` | `SS.009+010` — Keuangan & Pelaporan (Level 9) |
| **F** | `chuwi` | Chuwi MiniBook (Linux Kiosk) | 12 GB | — | `100.109.244.60` | Display Wall (Grafana, Odoo, Status Agen) |

---

## 🚀 Quick Start

### 1. Uji Lokal Orchestrator & Validasi Konfigurasi (Tanpa Docker)

```bash
# Validasi seluruh docker-compose.yml, mount path, YAML, dan JSON
PYTHONPATH=orchestrator/src python3 -m waqf_orchestrator validate-configs

# Jalankan simulasi penuh pipeline SS.003+004 -> SS.005+006 -> SS.001+002 -> SS.007+008 -> SS.009+010
PYTHONPATH=orchestrator/src python3 -m waqf_orchestrator run-pipeline --sample

# Uji failover jika Node E offline
PYTHONPATH=orchestrator/src python3 -m waqf_orchestrator run-pipeline --sample --offline node-e

# Sinkronisasi manifest LSP BWI
./scripts/lsp-bwi-sync.sh

# Jalankan unit & integration tests
PYTHONPATH=orchestrator/src pytest -v
```

### 2. Deployment Per Node (Cluster Tailscale)

```bash
# Siapkan environment dari template
cp shared/env.example .env

# Node A (Pengelolaan, Odoo 19, N8N, Prometheus/Loki/Grafana)
docker compose --env-file .env -f node-a/docker-compose.yml up -d --build

# Node B (Penerimaan + Ollama Light + Promtail)
docker compose --env-file .env -f node-b/docker-compose.yml up -d --build

# Node C (Penjagaan Lightweight + Eclipse Mosquitto MQTT)
docker compose --env-file .env -f node-c/docker-compose.yml up -d --build

# Node D (Penyaluran + Ollama Secondary)
docker compose --env-file .env -f node-d/docker-compose.yml up -d --build

# Node E (macOS Apple M4 + OrbStack + Ollama Primary + 9Router)
./node-e/setup-macos.sh

# Node F (Linux Kiosk Display)
./node-f/dashboard/launch-kiosk.sh
```

Atau gunakan skrip otomatis per node Linux:

```bash
./scripts/setup-node.sh node-a
./scripts/health-check.sh --mode all
```

### Access Services

| Service | URL | Node | LSP BWI |
|---------|-----|------|---------|
| Odoo 19 ERP | `http://100.101.211.85:8069` | A | `SS.001+002` |
| N8N Automation | `http://100.101.211.85:5678` | A | `SS.001+002` |
| Grafana | `http://100.101.211.85:3000` | A | Monitoring |
| Prometheus | `http://100.101.211.85:9090` | A | Monitoring |
| Loki | `http://100.101.211.85:3100` | A | Log Aggregation |
| Agent Endpoints (A–E) | `http://<NODE_IP>:8101..8105/health` | A–E | `SS.001`–`SS.010` |
| 9Router Gateway | `http://100.86.164.2:4000` | E | LLM Routing |
| Ollama Primary / Secondary / Light | `:11434` (Nodes E / D / B) | E, D, B | Inference |
| Mosquitto MQTT | `100.65.222.9:1883` | C | `SS.005+006` |

---

## 📁 Repo Structure

```
waqf-agentic-workflow/
├── README.md
├── LICENSE
├── .gitignore
├── .github/workflows/                 # validate, health-check, deploy-node-{a..d}, release
├── docs/
│   ├── architecture.md
│   ├── failover.md
│   ├── lsp-bwi-schemes.md
│   ├── lsp-bwi-manifest.json
│   └── troubleshooting.md
├── orchestrator/                      # Python 3.11+ multi-agent runtime & Dockerfile
│   ├── Dockerfile
│   ├── pyproject.toml
│   └── src/waqf_orchestrator/
├── node-a/                            # SS.001+002 — Odoo 19, N8N, Postgres 17, Loki/Prom/Grafana
├── node-b/                            # SS.003+004 — Penerimaan, Ollama Light, Promtail
├── node-c/                            # SS.005+006 — Penjagaan Lightweight, Mosquitto MQTT
├── node-d/                            # SS.007+008 — Penyaluran, Ollama Secondary
├── node-e/                            # SS.009+010 — Keuangan Level 9, 9Router, Ollama Primary M4
├── node-f/                            # Display Operations Wall & Linux Kiosk
├── scripts/                           # setup-node.sh, health-check.sh, backup.sh, lsp-bwi-sync.sh
├── shared/
│   ├── env.example
│   └── nginx/waqf-cluster.conf
└── tests/                             # Pytest suite (schemes, sharia guard, pipeline, HTTP/CLI)
```

---

## 📜 License

MIT License — Wakaf Produktif Initiative / [Asosiasi Nazhir Indonesia (ANI)](https://github.com/asosiasinazhir)

> **Project:** WAQF (Waqf Agentic Workflow)  
> **Certification:** LSP BWI (Badan Wakaf Indonesia)  
> **Ecosystem:** [ani.or.id](https://www.ani.or.id) · [nazhir.id](https://nazhir.id) · [fwp.or.id](https://fwp.or.id)
