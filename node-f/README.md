# Node F — Dashboard Display (`chuwi`)

Node F berfungsi khusus sebagai **display kiosk** (Grafana, Odoo 19, N8N, dan status seluruh agen LSP BWI `SS.001`–`SS.010`). Tidak menjalankan container LLM atau database berat.

## Cara Menjalankan di Linux Kiosk
1. Pastikan Tailscale aktif (`sudo tailscale up`).
2. Jalankan `./dashboard/launch-kiosk.sh` untuk membuka `dashboard/index.html` dan Grafana Node A dalam mode kiosk.
