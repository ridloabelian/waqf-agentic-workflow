# LSP BWI Certification Schemes — Agent & Odoo 19 Mapping

## Overview

WAQF (Waqf Agentic Workflow) memetakan **10 skema sertifikasi LSP BWI (Lembaga Sertifikasi Profesi Badan Wakaf Indonesia)** ke lima node agen AI terdistribusi, dilengkapi guardrail kepatuhan syariah (`ShariaGuard`) dan integrasi model ERP **Odoo 19** (`asosiasinazhir/waqf-odoo-modules`).

---

## Scheme Breakdown

### SS.001 — Perencanaan Pengelolaan & Pengembangan Harta Benda Wakaf
- **Type:** Okupasi | **Level:** 0 | **Node:** A (`gmktec`, `:8101`) | **Role:** `pengembangan`
- **Odoo 19 Models:** `waqf.asset`
- **Functions:** Analisis kelayakan investasi syariah, perencanaan pengembangan aset produktif, optimasi portofolio, penilaian risiko.

### SS.002 — Pelaksanaan Pengelolaan & Pengembangan Harta Benda Wakaf
- **Type:** Klaster | **Level:** 0 | **Node:** A (`gmktec`, `:8101`) | **Role:** `pengembangan`
- **Odoo 19 Models:** `waqf.asset`
- **Functions:** Monitoring aset real-time, penjadwalan maintenance, tracking ROI, pelaporan kinerja operasional.

### SS.003 — Perencanaan Penerimaan Harta Benda Wakaf
- **Type:** Okupasi | **Level:** 0 | **Node:** B (`rog`, `:8102`) | **Role:** `penerimaan`
- **Odoo 19 Models:** `waqf.pledge`, `waqf.type`
- **Functions:** Screening calon wakif (KYC/AML), due diligence harta benda, pencegahan *unidentified deposit*, validasi akad.

### SS.004 — Pelaksanaan Penerimaan Harta Benda Wakaf
- **Type:** Okupasi | **Level:** 0 | **Node:** B (`rog`, `:8102`) | **Role:** `penerimaan`
- **Odoo 19 Models:** `waqf.pledge`, `waqf.type`
- **Functions:** Verifikasi fisik & legal, kelengkapan AIW/APAIW (PPAIW + 2 saksi), jaminan keutuhan pokok wakaf 100% dari potongan MDR, registrasi Odoo.

### SS.005 — Perencanaan Penjagaan Harta Benda Wakaf
- **Type:** Klaster | **Level:** — | **Node:** C (`msi`, `:8103`, lightweight) | **Role:** `penjagaan`
- **Odoo 19 Models:** `waqf.asset`, `waqf.asset.inspection`
- **Functions:** Perencanaan sistem keamanan, risk assessment aset, perencanaan takaful aset, jadwal audit kepatuhan.

### SS.006 — Pelaksanaan Penjagaan Harta Benda Wakaf
- **Type:** Okupasi | **Level:** 0 | **Node:** C (`msi`, `:8103`, lightweight) | **Role:** `penjagaan`
- **Odoo 19 Models:** `waqf.asset`, `waqf.asset.inspection`
- **Functions:** Normalisasi telemetri IoT MQTT (`waqf/assets/+/telemetry`, `waqf/assets/+/alerts`), eksekusi inspeksi berkala, respons insiden.

### SS.007 — Perencanaan Penyaluran Manfaat & Hasil Pengembangan
- **Type:** Klaster | **Level:** — | **Node:** D (`zenbook`, `:8104`) | **Role:** `penyaluran`
- **Odoo 19 Models:** `waqf.distribution.program`, `waqf.beneficiary`
- **Functions:** Perencanaan program distribusi, screening kelayakan *mauquf 'alaih*, penilaian proyeksi dampak (SROI), strategi distribusi.

### SS.008 — Pelaksanaan Penyaluran Manfaat & Hasil Pengembangan
- **Type:** Okupasi | **Level:** 0 | **Node:** D (`zenbook`, `:8104`) | **Role:** `penyaluran`
- **Odoo 19 Models:** `waqf.distribution`, `waqf.beneficiary`
- **Functions:** Eksekusi penyaluran manfaat, monitoring penerima, pengumpulan umpan balik, pelaporan realisasi penyaluran.

### SS.009 — Penyajian Informasi Kinerja Keuangan Lembaga Pengelola
- **Type:** Klaster | **Level:** 9 (Expert) | **Node:** E (`macbook-pro`, `:8105`) | **Role:** `keuangan`
- **Odoo 19 Models:** `waqf.nazhir.share`, `waqf.psak112.report.wizard`
- **Functions:** Analisis kinerja keuangan (M4 Primary Ollama + 9Router), validasi batas hak nazhir maksimal 10% hasil bersih (UU No. 41/2004 Pasal 12), metrik real-time.

### SS.010 — Penyusunan Laporan Keuangan Lembaga Pengelola
- **Type:** Klaster | **Level:** 9 (Expert) | **Node:** E (`macbook-pro`, `:8105`) | **Role:** `keuangan`
- **Odoo 19 Models:** `waqf.nazhir.share`, `waqf.psak112.report.wizard`
- **Functions:** Pelaporan standar PSAK 112 & PSAK 412, pemisahan akun wakaf dan infak, generasi jejak audit SHA-256 tamper-evident.

---

## Agent HTTP API & Machine-Readable Manifest

Setiap node menjalankan `waqf-orchestrator` HTTP server (`GET /health`, `GET /metrics`, `GET /api/v1/schemes`, `POST /api/v1/compliance/check`, `POST /api/v1/agents/<role>/execute`, `POST /api/v1/pipeline/run`, `GET /api/v1/audit`).

Sinkronisasi manifest JSON dilakukan via:

```bash
./scripts/lsp-bwi-sync.sh
# Menghasilkan docs/lsp-bwi-manifest.json
```

---

> **Source:** [LSP BWI Skema Sertifikasi](https://www.lspbwi.com/skema.php) · [Asosiasi Nazhir Indonesia (ANI)](https://github.com/asosiasinazhir)
