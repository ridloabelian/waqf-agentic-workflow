#!/bin/bash
set -euo pipefail

# Setup Node E (MacBook Pro M4 — SS.009+010 Keuangan & Pelaporan Level 9)
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "=== WAQF Node E Setup (macOS Apple M4) ==="
if ! command -v brew >/dev/null 2>&1; then
  echo "Homebrew belum terpasang. Silakan pasang Homebrew terlebih dahulu."
  exit 1
fi

brew install --cask orbstack || true
brew install tailscale ollama || true

echo "Memastikan Ollama mendengarkan koneksi Tailscale (0.0.0.0:11434)..."
launchctl setenv OLLAMA_HOST "0.0.0.0:11434" || true

if pgrep -x ollama >/dev/null 2>&1; then
  echo "Ollama sudah berjalan."
else
  echo "Menjalankan Ollama di latar belakang..."
  nohup env OLLAMA_HOST=0.0.0.0:11434 ollama serve >/tmp/waqf-ollama.log 2>&1 &
  sleep 3
fi

bash "${SCRIPT_DIR}/ollama/pull-models.sh"

echo "Menjalankan stack Docker Node E (hermes-keuangan + node-exporter)..."
cd "${SCRIPT_DIR}"
docker compose up -d --build

echo "Node E setup selesai. Endpoint agent: http://100.86.164.2:8105/health"
