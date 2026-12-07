#!/usr/bin/env bash
# Pull primary Apple M4 Ollama models natively on Node E (macOS)
set -euo pipefail

if ! command -v ollama >/dev/null 2>&1; then
  echo "[node-e] ERROR: 'ollama' CLI not found. Install with: brew install ollama" >&2
  exit 1
fi

if ! curl -fsS --max-time 3 "http://127.0.0.1:11434/api/tags" >/dev/null 2>&1; then
  echo "[node-e] ERROR: Ollama server is not responding on 127.0.0.1:11434." >&2
  echo "[node-e] Start it with: OLLAMA_HOST=0.0.0.0:11434 ollama serve" >&2
  exit 1
fi

MODELS=("qwen2.5:14b" "llama3.1:8b")

for model in "${MODELS[@]}"; do
  echo "[node-e] Pulling model '${model}' on Apple M4 Ollama..."
  ollama pull "${model}"
done

echo "[node-e] Installed models:"
ollama list
