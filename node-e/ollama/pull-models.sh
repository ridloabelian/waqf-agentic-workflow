#!/bin/bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "Pulling primary Ollama models on Node E (Apple M4)..."
ollama pull qwen2.5:7b
ollama pull qwen2.5:14b

echo "Creating specialized PSAK 112/412 model 'waqf-keuangan'..."
ollama create waqf-keuangan -f "${SCRIPT_DIR}/Modelfile.waqf-keuangan"
echo "Node E Ollama models ready."
