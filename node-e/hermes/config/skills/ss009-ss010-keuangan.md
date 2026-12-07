---
name: ss009-ss010-keuangan
description: SOP analisis kinerja keuangan (SS.009) dan penyusunan laporan keuangan PSAK 412/112 (SS.010) level 9 pada Node E.
schemes:
  - SS.009
  - SS.010
node: node-e
level: 9
---

# Skill: Keuangan & Pelaporan Lembaga Pengelola Wakaf (SS.009 + SS.010)

## 1. SS.009 — Analisis Kinerja Keuangan Lembaga Pengelola
Hitung dan sajikan indikator utama per periode:
- **Net Portfolio Yield (%)**: `(Hasil Pengelolaan Bersih / Total Aset Wakaf Produktif) × 100`
- **Rasio Hak Nazhir (%)**: `(Bagian Nazhir / Hasil Pengelolaan Bersih) × 100` — **wajib `≤ 10%`** (UU 41/2004 Pasal 12).
- **Distribution Coverage Ratio**: `(Realisasi Penyaluran ke Mauquf 'Alaih / Alokasi Penyaluran Tersedia) × 100`
- **Operating Expense Ratio**: `(Beban Operasional Nazhir / Total Penerimaan & Hasil) × 100`
- **Penerimaan vs Pertumbuhan Aset**: tren QoQ/YoY penerimaan wakaf permanen vs temporer.

## 2. SS.010 — Penyusunan Laporan Keuangan Standar PSAK 412 (112)
Setiap paket laporan keuangan periodik wajib mencakup 5 komponen PSAK 412:
1. **Laporan Posisi Keuangan**: pemisahan aset wakaf permanen, aset wakaf temporer, dan aset kelolaan operasional nazhir.
2. **Laporan Rincian Aset Wakaf**: klasifikasi tanah/bangunan, wakaf uang, surat berharga syariah, serta akumulasi penyusutan/penurunan nilai.
3. **Laporan Aktivitas**: penerimaan wakaf (*permanen* vs *temporer*), hasil pengelolaan & pengembangan, beban penyaluran manfaat, bagian nazhir, dan surplus/(defisit).
4. **Laporan Arus Kas**: aktivitas operasi, investasi aset wakaf produktif, dan pendanaan/penyaluran.
5. **Catatan atas Laporan Keuangan (CaLK)** + **Audit Trail**: referensi ke ID transaksi Odoo (`account.move`, `waqf.pledge`, `waqf.distribution`), *trace_id* n8n, dan bukti inspeksi Node C.

## 3. Format Output Terstruktur
```json
{
  "schemes": ["SS.009", "SS.010"],
  "certification_level": 9,
  "accounting_standard": "PSAK 412 (112)",
  "period": "YYYY-MM",
  "kpis": {
    "net_portfolio_yield_pct": 0.0,
    "nazhir_share_pct": 0.0,
    "nazhir_cap_compliant": true,
    "distribution_ratio_pct": 0.0
  },
  "statements_ready": {
    "posisi_keuangan": true,
    "rincian_aset_wakaf": true,
    "aktivitas": true,
    "arus_kas": true,
    "calk": true
  },
  "reconciliation_required": [],
  "audit_trail_refs": []
}
```
