# WAQF — Waqf Agentic Workflow

> **W**akaf **A**gentic **W**orkflow  
> Distributed AI agent orchestration mapped to 10 LSP BWI (Badan Wakaf Indonesia) nazhir certification schemes (SS.001–SS.010) across 5 agent nodes + 1 operations display.

---

## 📋 Architecture Overview

```
┌─────────────────────────────────────────────────────────────────────────┐
│                         WAQF AGENTIC WORKFLOW                           │
│                    (Tailscale Mesh Network — 6 Nodes)                   │
├─────────────────────────────────────────────────────────────────────────┤
│  NODE A (SS.001+002)    │  NODE B (SS.003+004)    │  NODE C (SS.005+006)│
│  ┌─────────────────┐    │  ┌─────────────────┐    │  ┌─────────────────┐│
│  │ PENGEMBANGAN    │    │  │ PENERIMAAN      │    │  │ PENJAGAAN       ││
│  │ Agent           │    │  │ Agent           │    │  │ Agent           ││
│  │ • Perencanaan   │    │  │ • Perencanaan   │    │  │ • Keamanan aset ││
│  │   investasi     │    │  │   penerimaan    │    │  │ • Maintenance   ││
│  │ • Monitoring    │    │  │ • Verifikasi    │    │  │ • Compliance    ││
│  │   aset          │    │  │   harta wakaf   │    │  │   audit         ││
│  │ • Optimasi      │    │  │ • Registrasi    │    │  │ • Risk          ││
│  │   portfolio     │    │  │   database      │    │  │   assessment    ││
│  └─────────────────┘    │  └─────────────────┘    │  └─────────────────┘│
├─────────────────────────┼─────────────────────────┼─────────────────────┤
│  NODE D (SS.007+008)    │  NODE E (SS.009+010)    │  NODE F (Display)   │
│  ┌─────────────────┐    │  ┌─────────────────────┐│  ┌─────────────────┐│
│  │ PENYALURAN      │    │  │ KEUANGAN &          ││  │ DASHBOARD       ││
│  │ Agent           │    │  │ PELAPORAN           ││  │ (Kiosk/Browser) ││
│  │ • Perencanaan   │    │  │ Agent (Level 9)     ││  │ • Grafana view  ││
│  │   penyaluran    │    │  │ • Analisis kinerja  ││  │ • Portal LSP BWI││
│  │ • Distribusi    │    │  │   keuangan (M4)     ││  │ • Alert display ││
│  │   manfaat       │    │  │ • Laporan PSAK 412  ││  └─────────────────┘│
│  │ • Monitoring    │    │  │ • 9Router gateway   ││                     │
│  │   penerima      │    │  │ • Audit trail       ││                     │
│  └─────────────────┘    │  └─────────────────────┘│                     │
└─────────────────────────────────────────────────────────────────────────┘
```

See [docs/architecture.md](docs/architecture.md) for full network diagrams, port mappings, database isolation, and LLM failover hierarchy.

---

## 🏛️ LSP BWI Certification Schemes

| # | Kode | Skema | Jenis | Level | Node | Domain |
|---|------|-------|-------|-------|------|--------|
| 1 | SS.001 | **Perencanaan Pengelolaan & Pengembangan Harta Benda Wakaf** | Okupasi | 0 | **A** | Pengembangan |
| 2 | SS.002 | **Pelaksanaan Pengelolaan & Pengembangan Harta Benda Wakaf** | Klaster | 0 | **A** | Pengembangan |
| 3 | SS.003 | **Perencanaan Penerimaan Harta Benda Wakaf** | Okupasi | 0 | **B** | Penerimaan |
| 4 | SS.004 | **Pelaksanaan Penerimaan Harta Benda Wakaf** | Okupasi | 0 | **B** | Penerimaan |
| 5 | SS.005 | **Perencanaan Penjagaan Harta Benda Wakaf** | Klaster | — | **C** | Penjagaan |
| 6 | SS.006 | **Pelaksanaan Penjagaan Harta Benda Wakaf** | Okupasi | 0 | **C** | Penjagaan |
| 7 | SS.007 | **Perencanaan Penyaluran Manfaat & Hasil Pengembangan** | Klaster | — | **D** | Penyaluran |
| 8 | SS.008 | **Pelaksanaan Penyaluran Manfaat & Hasil Pengembangan** | Okupasi | 0 | **D** | Penyaluran |
| 9 | SS.009 | **Penyajian Informasi Kinerja Keuangan Lembaga Pengelola** | Klaster | 9 | **E** | Keuangan |
| 10 | SS.010 | **Penyusunan Laporan Keuangan Lembaga Pengelola** | Klaster | 9 | **E** | Keuangan |

---

## 🖥️ Node Specifications & Assignment

| Node | Hardware | CPU | RAM | GPU | Storage | OS | MagicDNS | Tailscale IP | LSP BWI Role |
|------|----------|-----|-----|-----|---------|----|----------|--------------|--------------|
| **A** | GMKtec NucBox K8 Plus | Ryzen 7 8845HS (8C/16T) | 12 GB | Radeon 780M | NVMe 1 TB | Linux | `gmktec` | `100.101.211.85` | **SS.001+002** — Pengelolaan & Pengembangan |
| **B** | ASUS ROG Strix GL504GM | i7-8750H (6C/12T) | 16 GB | GTX 1060 Mobile | SSD 98 GB | Ubuntu | `rog` | `100.71.78.45` | **SS.003+004** — Penerimaan Wakaf |
| **C** | MSI Bravo 15 A4DDR | Ryzen 7 4800H (8C/16T) | 8 GB | RX 5500M | SSD 500 GB | Ubuntu | `msi` | `100.65.222.9` | **SS.005+006** — Penjagaan Aset |
| **D** | ZenBook 14 UX433FA | i7-8565U (4C/8T) | 16 GB | UHD 620 | NVMe 512 GB | Linux (Omarchy) | `zenbook` | `100.115.177.88` | **SS.007+008** — Penyaluran Manfaat |
| **E** | MacBook Pro M4 | Apple M4 (ARM64) | 16 GB | M4 GPU | SSD 1.8 TB | macOS | `macbook-pro` | `100.86.164.2` | **SS.009+010** — Keuangan & Pelaporan |
| **F** | Chuwi MiniBook | Celeron J4125 (4C/4T) | 12 GB | Intel UHD | SSD 75 GB | Linux (Fedora) | `chuwi` | `100.109.244.60` | **Dashboard Display** |

### Cluster Totals
- **CPU:** 38 Cores / 52 Threads
- **RAM:** 80 GB
- **GPU:** M4, Radeon 780M, GTX 1060, RX 5500M, UHD 620
- **Storage:** ~3.5 TB

---

## 🎯 Node Detail — Per LSP BWI Scheme

### Node A — Pengelolaan & Pengembangan (SS.001 + SS.002)
**Hardware:** GMKtec NucBox K8 Plus (Ryzen 7 8845HS, 12GB RAM, 1TB NVMe, dual 2.5G LAN)

**Services:**
- **Odoo ERP** — Core wakaf management system (`waqf_erp`)
- **n8n** — Workflow automation untuk SS.001–SS.010 (database terpisah `n8n`)
- **PostgreSQL 16** — Primary database (multi-DB isolation)
- **Grafana + Prometheus + Loki** — Monitoring & log aggregation cluster

**Agent Functions:**
- SS.001: Perencanaan investasi, analisis ROI, portfolio optimization
- SS.002: Monitoring aset real-time, maintenance scheduling, performance tracking

---

### Node B — Penerimaan Wakaf (SS.003 + SS.004)
**Hardware:** ASUS ROG Strix (i7-8750H, 16GB RAM, GTX 1060, SSD 98GB)

**Services:**
- **Hermes Agent** — Penerimaan & verifikasi workflow (`hermes-penerimaan`)
- **Ollama (light)** — Local LLM untuk verifikasi dokumen (`qwen2.5:7b`, `phi4-mini`)
- **Promtail + Node Exporter** — Log shipping ke Node A Loki & disk monitoring

**Agent Functions:**
- SS.003: Perencanaan penerimaan, screening wakif, due diligence
- SS.004: Verifikasi harta wakaf, registrasi database, legal compliance (AIW/APAIW)

**Note:** Storage 98GB tipis — log ship ke Node A Loki, Docker prune mingguan otomatis via `setup-node.sh`.

---

### Node C — Penjagaan Aset (SS.005 + SS.006)
**Hardware:** MSI Bravo 15 (Ryzen 7 4800H, 8GB RAM, RX 5500M, SSD 500GB)

**Services:**
- **Hermes Agent (lightweight)** — Monitoring & security (`mem_limit: 4g`, text-only, delegasi LLM ke Node E 9Router)
- **Eclipse Mosquitto MQTT** — Surveillance & IoT telemetry broker (`:1883`, WS `:9001`)

**Agent Functions:**
- SS.005: Perencanaan keamanan, risk assessment, *takaful*/insurance planning
- SS.006: Real-time monitoring, maintenance alerts, compliance audit

**Note:** RAM 8GB — lightweight mode, text-only agents, no embeddings, no local Ollama.

---

### Node D — Penyaluran Manfaat (SS.007 + SS.008)
**Hardware:** ZenBook 14 (i7-8565U, 16GB RAM, NVMe 512GB)

**Services:**
- **Hermes Agent** — Distribusi & *mauquf 'alaih* management (`hermes-penyaluran`)
- **Ollama (secondary)** — Light models: `phi4`, `qwen2.5:7b` (`OLLAMA_NUM_PARALLEL=1`)

**Agent Functions:**
- SS.007: Perencanaan penyaluran, beneficiary screening, impact assessment, batas hak nazhir ≤10%
- SS.008: Distribusi manfaat, monitoring penerima, feedback collection

---

### Node E — Keuangan & Pelaporan (SS.009 + SS.010)
**Hardware:** MacBook Pro M4 (Apple M4, 16GB RAM, 1.8TB SSD)

**Services:**
- **Ollama (primary, native macOS)** — Main LLM inference server (`qwen2.5:14b`, `llama3.1:8b` via Metal)
- **9Router** — OpenAI-compatible routing & failover gateway (`:20128`)
- **Hermes Agent (Level 9)** — Financial analysis & PSAK 412/112 report generation (`hermes-keuangan`)

**Agent Functions:**
- SS.009: Analisis kinerja keuangan (M4 Neural Engine), real-time KPI dashboard
- SS.010: Generasi laporan keuangan PSAK 412/112 otomatis, audit trail, compliance reporting

**Note:** M4 Unified Memory optimal untuk analitik & report generation; sekaligus target replikasi backup Node A.

---

### Node F — Dashboard Display
**Hardware:** Chuwi MiniBook (`chuwi`, Celeron J4125, 12GB RAM, Linux Fedora / Windows 11)

**Services:**
- **Operations Portal & Grafana Kiosk** (`node-f/dashboard/index.html` & `launch-kiosk.sh`)
- **Tailscale** — Secure access via MagicDNS

**Note:** Celeron lemah — hanya display, semua compute dijalankan di Node A–E.

---

## 🔄 Failover Strategy

| If Node Fails | Failover To | Impact |
|---------------|-------------|--------|
| A (SS.001+002) | E (`macbook-pro`) | Odoo + DB migrate dari backup 6-jam, performa turun |
| B (SS.003+004) | D (`zenbook`) | Verifikasi pindah via `NODE_B_HOST=zenbook` |
| C (SS.005+006) | A (`gmktec`) | MQTT & monitoring pindah ke Node A |
| D (SS.007+008) | B (`rog`) | Penyaluran pindah via `NODE_D_HOST=rog` |
| E (SS.009+010) | D (`zenbook`) | Inference pindah ke Ollama secondary |
| F (Display) | Any node (Browser/VNC) | Portal & Grafana accessible dari mana saja |

Lihat prosedur lengkap langkah demi langkah di [docs/failover.md](docs/failover.md).

---

## ⚠️ Known Issues & Mitigations

| Node | Issue | Mitigation |
|------|-------|------------|
| A | Single point of failure untuk DB | Backup PostgreSQL (`waqf_erp` + `n8n`) & filestore ke Node E tiap 6 jam (`scripts/backup.sh`) |
| B | Storage 98GB tipis | Docker prune weekly otomatis (`setup-node.sh`), log ship via Promtail ke Loki, cek ruang disk di `pull-models.sh` |
| C | RAM 8GB terbatas | Lightweight agents (`mem_limit: 4g`), text-only, no embeddings, no Ollama lokal |
| D | CPU U-series low-power | Single-concurrency light models (`OLLAMA_NUM_PARALLEL=1`, `OLLAMA_MAX_LOADED_MODELS=1`) |
| E | macOS = Docker beda | Gunakan OrbStack/Docker Desktop + native macOS Ollama (`OLLAMA_HOST=0.0.0.0:11434`) via `host.docker.internal` |
| F | Celeron J4125 lemah | Kiosk browser ringan (`node-f/dashboard/index.html`) tanpa container lokal |

Lihat panduan solusi lengkap di [docs/troubleshooting.md](docs/troubleshooting.md).

---

## 🚀 Quick Start

### Prerequisites
- Tailscale installed & authenticated di semua node dengan MagicDNS aktif
- SSH key-based auth configured antar node (`WAQF_SSH_USER`)
- Docker + Docker Compose v2 di Linux nodes (A, B, C, D) dan OrbStack/Docker Desktop di macOS (Node E)

### 1. Siapkan Environment
```bash
cp shared/env.example .env
chmod 600 .env
# Edit .env dan ganti seluruh nilai CHANGE_ME_*
```

### 2. Setup & Jalankan Per Node
```bash
# Node A (Linux / gmktec — SS.001+002)
./scripts/setup-node.sh node-a
docker compose -f node-a/docker-compose.yml up -d

# Node B (Ubuntu / rog — SS.003+004)
./scripts/setup-node.sh node-b
docker compose -f node-b/docker-compose.yml up -d --build
./node-b/ollama/pull-models.sh

# Node C (Ubuntu / msi — SS.005+006)
./scripts/setup-node.sh node-c
docker compose -f node-c/docker-compose.yml up -d --build

# Node D (Linux / zenbook — SS.007+008)
./scripts/setup-node.sh node-d
docker compose -f node-d/docker-compose.yml up -d --build
./node-d/ollama/pull-models.sh

# Node E (macOS / macbook-pro — SS.009+010)
OLLAMA_HOST=0.0.0.0:11434 ollama serve &
./node-e/ollama/pull-models.sh
docker compose -f node-e/docker-compose.yml up -d --build

# Node F (Linux / chuwi — Dashboard Display)
./node-f/dashboard/launch-kiosk.sh
```

### 3. Verifikasi Cluster & Skema LSP BWI
```bash
./scripts/lsp-bwi-sync.sh --check
./scripts/health-check.sh --services
```

### Access Services

| Service | URL (MagicDNS Default) | Node | LSP BWI |
|---------|------------------------|------|---------|
| Odoo ERP | `http://gmktec:8069` | A | SS.001+002 |
| n8n | `http://gmktec:5678` | A | SS.001–SS.010 |
| Grafana | `http://gmktec:3000` | A | Monitoring |
| Prometheus | `http://gmktec:9090` | A | Monitoring |
| Loki | `http://gmktec:3100/ready` | A | Log Aggregation |
| 9Router | `http://macbook-pro:20128` | E | LLM Gateway |
| Ollama Primary | `http://macbook-pro:11434` | E | SS.009+010 |
| Ollama Secondary | `http://zenbook:11434` | D | SS.007+008 |
| Ollama Light | `http://rog:11434` | B | SS.003+004 |
| Mosquitto MQTT | `mqtt://msi:1883` | C | SS.005+006 |

---

## 📁 Repo Structure

```
waqf-agentic-workflow/
├── .gitignore
├── LICENSE
├── README.md                                  # This file
├── .github/
│   └── workflows/
│       ├── validate.yml                       # Compose, YAML, JSON, bash, LSP BWI checks
│       ├── health-check.yml                   # Scheduled Tailscale cluster health check
│       ├── deploy-node-a.yml                  # Auto-deploy Node A
│       ├── deploy-node-b.yml                  # Auto-deploy Node B
│       ├── deploy-node-c.yml                  # Auto-deploy Node C
│       ├── deploy-node-d.yml                  # Auto-deploy Node D
│       └── release.yml                        # Tag release & changelog
├── docs/
│   ├── architecture.md                        # Topology, port matrix, LLM & DB isolation
│   ├── lsp-bwi-schemes.md                     # LSP BWI scheme breakdown (SS.001–SS.010)
│   ├── failover.md                            # Failover & failback runbooks (A–F)
│   └── troubleshooting.md                     # Operational fixes & mitigations
├── node-a/                                    # SS.001+002 — Pengelolaan & Pengembangan
│   ├── docker-compose.yml
│   ├── postgres/init-databases.sh             # Separate waqf_erp & n8n databases
│   ├── odoo/
│   │   ├── config/odoo.conf
│   │   └── addons/
│   ├── n8n/
│   │   ├── README.md
│   │   └── workflows/                         # Importable n8n JSON templates
│   └── monitoring/
│       ├── prometheus.yml
│       ├── loki-config.yml
│       └── grafana/
├── node-b/                                    # SS.003+004 — Penerimaan Wakaf
│   ├── docker-compose.yml
│   ├── hermes/config/                         # config.yaml, SOUL.md, skills/
│   ├── ollama/pull-models.sh
│   └── promtail/config.yml
├── node-c/                                    # SS.005+006 — Penjagaan Aset
│   ├── docker-compose.yml
│   ├── hermes/config/                         # Lightweight text-only config & skills/
│   └── mosquitto/config/mosquitto.conf
├── node-d/                                    # SS.007+008 — Penyaluran Manfaat
│   ├── docker-compose.yml
│   ├── hermes/config/                         # config.yaml, SOUL.md, skills/
│   └── ollama/pull-models.sh
├── node-e/                                    # SS.009+010 — Keuangan & Pelaporan
│   ├── docker-compose.yml
│   ├── 9router/                               # routes.example.json & README.md
│   ├── hermes/config/                         # Level 9 PSAK 412 config & skills/
│   └── ollama/                                # pull-models.sh & macOS Metal README
├── node-f/                                    # Dashboard Display (Chuwi MiniBook)
│   ├── README.md
│   └── dashboard/                             # index.html & launch-kiosk.sh
├── scripts/
│   ├── setup-node.sh                          # Bootstrap script per node
│   ├── health-check.sh                        # Cluster & service health monitor
│   ├── backup.sh                              # 6h PostgreSQL + filestore backup to Node E
│   └── lsp-bwi-sync.sh                        # SS.001–SS.010 artifact verification
└── shared/
    ├── env.example                            # Environment template (MagicDNS defaults)
    ├── hermes/                                # Shared Hermes Dockerfile & entrypoint
    └── nginx/waqf.conf                        # Reverse proxy template
```

---

## 🛠️ Tech Stack

| Layer | Technology |
|-------|------------|
| AI/LLM | Ollama, OpenRouter |
| Orchestration | Hermes Agent, 9Router, n8n |
| ERP & Accounting | Odoo 17 (PSAK 412 / 112 ready) |
| IoT & Surveillance | Eclipse Mosquitto MQTT |
| Database | PostgreSQL 16 |
| Monitoring & Logs | Grafana, Prometheus, Loki, Promtail, Node Exporter |
| Networking | Tailscale Mesh + MagicDNS |
| Deployment | Docker Compose v2 & GitHub Actions |

---

## 📜 License

MIT License — Wakaf Produktif Initiative

---

> **Built by:** Ridlo Abelian  
> **Project:** WAQF (Waqf Agentic Workflow)  
> **Certification:** LSP BWI (Badan Wakaf Indonesia)  
> **Domain:** [fwp.or.id](https://fwp.or.id) — Forum Wakaf Produktif
