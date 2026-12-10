# WAQF Cluster Architecture (`SS.001`–`SS.010`)

## 1. Gambaran Umum

`waqf-agentic-workflow` mengorkestrasi 5 node komputasi agen AI + 1 node display di atas jaringan mesh **Tailscale**, memetakan setiap kompetensi **LSP BWI (Badan Wakaf Indonesia)** ke layanan ERP **Odoo 19** (`waqf-odoo-modules` berstandar `PSAK 112 / PSAK 412`), otomasi **N8N**, inferensi **Ollama / 9Router**, dan observabilitas **Prometheus + Loki + Grafana**.

```
Wakif / Ikrar Wakaf
  │
  ▼
[Node B: Penerimaan — SS.003+004] (rog, :8102)
  • ShariaGuard: cegah unidentified deposit, validasi AIW/APAIW, jaga pokok 100%
  • Ollama Light + Promtail -> Loki Node A
  │
  ▼
[Node C: Penjagaan — SS.005+006] (msi, :8103, 8GB lightweight)
  • Mode text-only, no-embeddings, tanpa Ollama lokal
  • Eclipse Mosquitto (:1883/:9001) -> normalisasi telemetri ke waqf.asset.inspection
  │
  ▼
[Node A: Pengelolaan & Pengembangan — SS.001+002] (gmktec, :8101)
  • Odoo 19 ERP (:8069, DB: waqf_erp) + N8N (:5678, DB: waqf_n8n)
  • PostgreSQL 17 terpisah + Prometheus (:9090) + Loki (:3100) + Grafana (:3000)
  │
  ▼
[Node D: Penyaluran Manfaat — SS.007+008] (zenbook, :8104)
  • Screening mauquf 'alaih, distribusi surplus, tracking SROI
  • Ollama Secondary (phi4, qwen2.5:7b)
  │
  ▼
[Node E: Keuangan & Pelaporan Level 9 — SS.009+010] (macbook-pro M4, :8105)
  • Ollama Primary M4 (:11434) + 9Router (:4000)
  • Validasi porsi nazhir <= 10% (UU 41/2004 Pasal 12), PSAK 112/412, Audit Hash SHA-256
  │
  ▼
[Node F: Operations Wall Display] (chuwi)
  • Kiosk browser menampilkan status agen A-E & Grafana
```

## 2. Topologi Node & Port Layanan

| Node | Hostname Tailscale | Default IP (Override via `.env`) | Skema LSP BWI | Port Utama |
| :--- | :--- | :--- | :--- | :--- |
| **A** | `gmktec` | `100.101.211.85` | `SS.001 + SS.002` | `8069` (Odoo 19), `5678` (N8N), `3000` (Grafana), `9090` (Prometheus), `3100` (Loki), `8101` (Agent) |
| **B** | `rog` | `100.71.78.45` | `SS.003 + SS.004` | `8102` (Agent), `11434` (Ollama Light), `9100` (Node Exporter) |
| **C** | `msi` | `100.65.222.9` | `SS.005 + SS.006` | `8103` (Agent lightweight), `1883`/`9001` (MQTT Mosquitto), `9100` |
| **D** | `zenbook` | `100.115.177.88` | `SS.007 + SS.008` | `8104` (Agent), `11434` (Ollama Secondary), `9100` |
| **E** | `macbook-pro` | `100.86.164.2` | `SS.009 + SS.010` | `8105` (Agent), `4000` (9Router), `11434` (Ollama Primary M4), `9100` |
| **F** | `chuwi` | `100.109.244.60` | Display | Kiosk browser ke Node A-E |

## 3. Guardrails Kepatuhan Syariah (`ShariaGuard`)

`orchestrator/src/waqf_orchestrator/sharia_guard.py` menjalankan validasi deterministik pada setiap tahap sebelum agen memodifikasi data ERP:
1. **Keutuhan Pokok Wakaf 100%**: potongan MDR *payment gateway* wajib ditalangi subsidi infak operasional (`subsidy_from_infak >= mdr_fee`).
2. **Pencegahan *Unidentified Deposit***: transaksi ikrar wajib memiliki `wakif_name`, `ikrar_verified` atau `ikrar_text`, `waqf_type`, dan `account_type`.
3. **Kelengkapan AIW/APAIW Benda Tidak Bergerak**: wajib menyertakan `ppaiw_name`, `witness_1_name`, dan `witness_2_name`.
4. **Batas Imbalan Nazhir (UU No. 41/2004 Pasal 12)**: `actual_nazhir_share <= 10%` dari `net_yield`.
5. **Pemisahan Akun PSAK 112 / PSAK 412**: akun wakaf (`wakaf_abadi`/`wakaf_temporer`) tidak boleh menggunakan kode akun yang sama dengan `infak_operasional`.

## 4. Keterkaitan Ekosistem Asosiasi Nazhir Indonesia (ANI)

- **ERP Inti**: [`waqf-odoo-docker`](https://github.com/asosiasinazhir/waqf-odoo-docker) & [`waqf-odoo-modules`](https://github.com/asosiasinazhir/waqf-odoo-modules) (Odoo 19 + PSAK 112/412).
- **Ledger Transparansi**: [`waqf-chain`](https://github.com/asosiasinazhir/waqf-chain) (menerima ringkasan *audit hash* SHA-256 dari Node E).
- **Dashboard Nasional & Akuisisi Wakif**: [`nazhir.id`](https://github.com/asosiasinazhir/nazhir.id) & [`nazhir-reach`](https://github.com/asosiasinazhir/nazhir-reach).
