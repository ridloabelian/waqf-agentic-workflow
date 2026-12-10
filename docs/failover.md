# WAQF Cluster Failover & Disaster Recovery Runbook

## 1. Matriks Failover Resmi

| Node Bermasalah | Skema Terdampak | Target Failover Primer | Cadangan Sekunder | Dampak Operasional |
| :--- | :--- | :--- | :--- | :--- |
| **Node A (`gmktec`)** | `SS.001 + SS.002` + Odoo + DB | **Node E (`macbook-pro`)** | Node D (`zenbook`) | Restore database dari backup 6-jam terakhir; latensi portal naik sementara |
| **Node B (`rog`)** | `SS.003 + SS.004` | **Node D (`zenbook`)** | Node E (`macbook-pro`) | Verifikasi penerimaan & Ollama light pindah ke ZenBook |
| **Node C (`msi`)** | `SS.005 + SS.006` | **Node A (`gmktec`)** | Node D (`zenbook`) | Agen penjagaan & digest telemetri MQTT dialihkan ke Node A |
| **Node D (`zenbook`)** | `SS.007 + SS.008` | **Node B (`rog`)** | Node E (`macbook-pro`) | Penyaluran manfaat pindah ke ROG (16GB RAM memadai) |
| **Node E (`macbook-pro`)** | `SS.009 + SS.010` + 9Router | **Node D (`zenbook`)** | Node B (`rog`) | Ollama secondary ZenBook menjadi inference utama; analitik melambat |
| **Node F (`chuwi`)** | Display Kiosk | **Semua Node** | — | Grafana (`:3000`) & Odoo (`:8069`) tetap dapat dibuka lewat browser/VNC mana saja |

## 2. Pengujian Failover via Orchestrator CLI

Untuk memverifikasi pengalihan agen secara deterministik tanpa mengubah klaster produksi:

```bash
PYTHONPATH=orchestrator/src python3 -m waqf_orchestrator run-pipeline --sample --offline node-e
```

## 3. Rantai Failover Inferensi LLM (`OllamaAnd9RouterClient`)

Ketika `LLM_PROVIDER=auto`, setiap permintaan agen mengikuti urutan prioritas berikut secara otomatis:
1. **9Router Gateway** (`http://<NODE_E_HOST>:4000/v1/chat/completions`)
2. **Ollama Primary — Node E M4** (`http://<NODE_E_HOST>:11434/api/chat`)
3. **Ollama Secondary — Node D ZenBook** (`http://<NODE_D_HOST>:11434/api/chat`)
4. **Ollama Light — Node B ROG** (`http://<NODE_B_HOST>:11434/api/chat`)
5. **OpenRouter Cloud** (aktif hanya jika `OPENROUTER_API_KEY` diisi pada `.env`)

## 4. Prosedur Restore PostgreSQL (Node A -> Node E)

Backup Node A dijalankan tiap 6 jam melalui `scripts/backup.sh` dan disinkronkan ke Node E (`BACKUP_REMOTE_PATH`):

```bash
# 1. Verifikasi integritas checksum backup
cd /Users/ridlo/waqf-backups/<TIMESTAMP>
shasum -a 256 -c SHA256SUMS

# 2. Restore ke instance Postgres cadangan di Node E
pg_restore -U odoo -d waqf_erp --clean --if-exists waqf_erp.dump
pg_restore -U n8n -d waqf_n8n --clean --if-exists waqf_n8n.dump
```
