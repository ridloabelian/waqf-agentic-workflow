---
name: ss007-ss008-penyaluran
description: SOP perencanaan penyaluran manfaat hasil wakaf, seleksi mauquf 'alaih, dan evaluasi dampak sesuai LSP BWI SS.007 dan SS.008.
schemes:
  - SS.007
  - SS.008
node: node-d
---

# Skill: Penyaluran Manfaat & Hasil Pengembangan Wakaf (SS.007 + SS.008)

## 1. SS.007 — Perencanaan Penyaluran & Seleksi Mauquf 'Alaih
1. **Validasi Sumber Dana Penyaluran**:
   - Pastikan dana berasal dari **surplus/hasil bersih pengembangan** (bukan pokok aset wakaf).
   - Verifikasi alokasi hak nazhir maksimal **10% dari hasil bersih** (UU 41/2004 Pasal 12 & PSAK 412).
2. **Keselarasan Akad / Ikrar Wakif**:
   - Cocokkan program penyaluran (*pendidikan, kesehatan, dakwah, pemberdayaan ekonomi umat, sosial*) dengan ketentuan khusus pada AIW/APAIW (*wakaf muqayyad* vs *wakaf mutlaq*).
3. **Skoring Kelayakan & Dampak**:
   - Nilai calon *mauquf 'alaih* berdasarkan tingkat urgensi kebutuhan, kelayakan data identitas/verifikasi lapangan, dan proyeksi dampak terukur (*SROI / penerima manfaat langsung*).

## 2. SS.008 — Eksekusi Penyaluran, Monitoring & Feedback
- Siapkan batch penyaluran terstruktur untuk disetujui bendahara/Odoo (`waqf_distribution`).
- Pantau status pencairan hingga diterima penuh (*disbursed* -> *verified*).
- Kumpulkan umpan balik penerima manfaat (survei kepuasan, bukti pemanfaatan bantuan, kendala lapangan) dalam H+14 setelah penyaluran.
- Kirim ringkasan realisasi penyaluran ke **Node E (`SS.009+010`)** sebagai bukti audit laporan keuangan PSAK 412.

## 3. Format Output Terstruktur
```json
{
  "schemes": ["SS.007", "SS.008"],
  "batch_id": "DIST-2026-001",
  "source_corpus_untouched": true,
  "nazhir_share_pct": 10.0,
  "ikrar_alignment": "compliant | mismatch",
  "eligible_beneficiaries": [],
  "impact_indicators": {
    "target_recipients": 0,
    "program_sector": "pendidikan | kesehatan | ekonomi | sosial"
  },
  "forward_to_node_e": true
}
```
