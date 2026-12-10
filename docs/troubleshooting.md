# WAQF Cluster Troubleshooting Guide

## 1. Node A (`gmktec`) — Odoo 19, PostgreSQL 17, N8N, Monitoring
- **Gejala:** N8N gagal migrasi atau tabel bertabrakan dengan Odoo.
  - **Solusi:** Pastikan container Postgres diinisialisasi menggunakan `node-a/postgres/init-databases.sh` sehingga `waqf_erp` (milik `odoo`) dan `waqf_n8n` (milik `n8n`) terpisah. Jika volume lama sudah terbuat sebelum pemisahan, buat DB `waqf_n8n` secara manual via `psql`.
- **Gejala:** Odoo kehabisan RAM ketika beban laporan PSAK 112 tinggi.
  - **Solusi:** Periksa `workers = 4` dan `limit_memory_hard = 2147483648` di `node-a/odoo/config/odoo.conf`.

## 2. Node B (`rog`) — Storage SSD 98GB Penuh
- **Gejala:** Disk root penuh akibat image Docker lama, log container, atau model Ollama besar.
  - **Solusi:**
    1. Pastikan rotasi log aktif (`max-size: "10m"`, `max-file: "3"` pada `node-b/docker-compose.yml`).
    2. Jalankan `docker system prune -af --filter "until=168h"`.
    3. Pastikan Promtail mengirim log ke Loki Node A (`http://100.101.211.85:3100/loki/api/v1/push`) dan gunakan hanya model ringan (`qwen2.5:7b` / `phi4`).

## 3. Node C (`msi`) — RAM 8GB OOM & MQTT Broker
- **Gejala:** Container `waqf-penjagaan-agent` ter-kill (OOM).
  - **Solusi:** Node C wajib memakai `HERMES_MODE=lightweight`, `HERMES_FEATURES=text-only,no-embeddings`, dan tidak boleh menjalankan Ollama lokal. Batas memori telah dikunci (`2G` untuk agent, `512M` untuk Mosquitto, `128M` untuk `node-exporter`).
- **Gejala:** Verifikasi MQTT broker gagal jika memakai `curl http://...:1883`.
  - **Solusi:** Port `1883` menggunakan protokol biner MQTT, bukan HTTP. Gunakan check TCP:
    `timeout 3 bash -c "</dev/tcp/100.65.222.9/1883"`.

## 4. Node D (`zenbook`) — CPU i7-8565U Throttling
- **Gejala:** Respons Ollama lambat atau laptop panas.
  - **Solusi:** Gunakan model kecil (`qwen2.5:7b` atau `phi4`) via `./node-d/ollama/pull-models.sh`, jangan muat model `14b+`.

## 5. Node E (`macbook-pro`) — macOS OrbStack & `host.docker.internal`
- **Gejala:** Container `waqf-keuangan-agent` tidak dapat menghubungi Ollama/9Router di host macOS.
  - **Solusi:** Pastikan Ollama di macOS berjalan dengan `OLLAMA_HOST=0.0.0.0:11434` (lihat `node-e/setup-macos.sh`), dan `extra_hosts: ["host.docker.internal:host-gateway"]` terpasang di `node-e/docker-compose.yml`.

## 6. CI/CD GitHub Actions (`validate.yml` & `deploy-node-*.yml`)
- **Gejala:** Workflow `health-check.yml` atau `deploy-node-*.yml` dilewati (skipped).
  - **Solusi:** Ini perilaku aman saat secrets belum dikonfigurasi. Tambahkan `TS_OAUTH_CLIENT_ID`, `TS_OAUTH_SECRET`, dan `SSH_PRIVATE_KEY` pada Repository Secrets GitHub jika ingin mengaktifkan deployment & cluster health check otomatis.
