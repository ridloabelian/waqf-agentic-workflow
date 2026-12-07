---
name: ss003-ss004-penerimaan
description: SOP dan checklist verifikasi penerimaan harta benda wakaf sesuai skema LSP BWI SS.003 dan SS.004.
schemes:
  - SS.003
  - SS.004
node: node-b
---

# Skill: Penerimaan Harta Benda Wakaf (SS.003 + SS.004)

## 1. SS.003 — Screening Wakif & Due Diligence
Evaluasi setiap pengajuan wakaf terhadap kriteria berikut:
- **Identitas & Kecakapan Hukum Wakif**:
  - Perorangan: dewasa, berakal sehat, tidak terhalang hukum, pemilik sah harta (`KTP/NIK`, bukti kepemilikan).
  - Organisasi / Badan Hukum: AD/ART yang mengizinkan berwakaf, keputusan rapat pengurus/RUPS, akta pendirian, NPWP.
- **Klasifikasi Harta Benda Wakaf**:
  - **Tidak bergerak**: tanah/bangunan (cek status bebas sengketa, bebas sita/hak tanggungan, zonasi tata ruang).
  - **Bergerak selain uang**: kendaraan, mesin, surat berharga syariah, HKI (cek nilai guna, biaya pemeliharaan vs manfaat).
  - **Uang (Wakaf Uang / Wakaf Melalui Uang)**: verifikasi sumber dana halal/anti-TPPU, kesesuaian LKS-PWU.
- **Keselarasan Mauquf 'Alaih & Peruntukan**:
  - Pastikan tujuan *mauquf 'alaih* jelas, permanen/berjangka sesuai akad, dan tidak bertentangan dengan prinsip syariah.

## 2. SS.004 — Verifikasi Dokumen & Registrasi
Periksa kelengkapan dokumen untuk eksekusi ikrar & pendaftaran:
1. Formulir permohonan wakaf & pernyataan kehendak Wakif.
2. Bukti kepemilikan sah asli (SHM/HGB/Akta/Bilyet Wakaf Uang).
3. Surat keterangan tidak sengketa dari pejabat berwenang (untuk tanah).
4. Draft atau salinan **AIW** (*Akta Ikrar Wakaf*) / **APAIW** (*Akta Pengganti Akta Ikrar Wakaf*) dari PPAIW.
5. Identitas 2 orang saksi yang memenuhi syarat serta SK Pengesahan Nazhir BWI.
6. Dokumentasi berita acara serah terima fisik & foto aset terverifikasi.

## 3. Format Output Terstruktur
Setiap evaluasi harus menghasilkan JSON dengan struktur:
```json
{
  "schemes": ["SS.003", "SS.004"],
  "wakif_status": "eligible | needs_review | rejected",
  "asset_category": "tidak_bergerak | bergerak_uang | bergerak_non_uang",
  "checklist": {
    "identitas_wakif": true,
    "bukti_kepemilikan": true,
    "bebas_sengketa_syariah": true,
    "aiw_apaiw_siap": false
  },
  "missing_documents": [],
  "risk_level": "low | medium | high",
  "recommended_action": "register_in_odoo | request_documents | escalate_legal"
}
```
