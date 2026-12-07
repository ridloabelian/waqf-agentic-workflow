---
name: ss005-ss006-penjagaan
description: SOP penjagaan aset wakaf, manajemen risiko, integrasi MQTT IoT, dan audit kepatuhan sesuai LSP BWI SS.005 dan SS.006.
schemes:
  - SS.005
  - SS.006
node: node-c
---

# Skill: Penjagaan Harta Benda Wakaf (SS.005 + SS.006)

## 1. Konvensi Topik MQTT (`mqtt-broker:1883`)
- Telemetri sensor aset: `waqf/assets/<asset_id>/sensors/<sensor_type>` (contoh: `door`, `motion`, `smoke`, `power`, `water_level`)
- Event kamera / NVR: `waqf/assets/<asset_id>/surveillance/events`
- Alert keluar hasil triase: `waqf/assets/<asset_id>/alerts`
- Heartbeat perangkat: `waqf/assets/<asset_id>/status`

## 2. SS.005 — Perencanaan Keamanan, Risiko & Asuransi Syariah
Untuk setiap aset aktif di Odoo:
1. Susun matriks risiko (*physical*, *legal/boundary*, *environmental*, *operational*).
2. Tentukan kontrol mitigasi (patroli, CCTV, sensor MQTT, sertifikat PBG/SLF, patok batas tanah, proteksi asuransi syariah/*takaful*).
3. Jadwalkan inspeksi periodik (harian untuk utilitas kritis, bulanan untuk bangunan/lahan produktif).

## 3. SS.006 — Pelaksanaan Monitoring, Pemeliharaan & Audit
Saat menerima event atau jadwal inspeksi:
- **Triase Insiden**:
  - `critical`: kebocoran gas/api, intrusi di luar jam operasional, kegagalan listrik utama -> eskalasi segera ke Nazhir penanggung jawab & Node A.
  - `warning`: sensor offline >15 menit, kelembaban tinggi, pemeliharaan terlambat -> buat tiket pemeliharaan di Odoo (`waqf_asset_management`).
  - `info`: check-in rutin penjaga/inspeksi normal -> catat log bukti kepatuhan.
- **Audit Kepatuhan**: pastikan setiap aset memiliki bukti inspeksi terbaru, polis perlindungan aktif, dan nol temuan batas lahan yang belum ditindaklanjuti.

## 4. Format Output Terstruktur
```json
{
  "schemes": ["SS.005", "SS.006"],
  "asset_id": "AST-001",
  "severity": "info | warning | critical",
  "category": "security | maintenance | legal_boundary | insurance | compliance",
  "summary": "Ringkasan temuan penjagaan aset",
  "immediate_actions": [],
  "escalate_to_node_a": false
}
```
