#!/bin/bash
set -euo pipefail

CONTAINER_NAME="${OLLAMA_CONTAINER:-waqf-ollama-penyaluran}"
MODELS=("qwen2.5:7b" "phi4")

echo "Pulling secondary Ollama models into container '$CONTAINER_NAME'..."
for model in "${MODELS[@]}"; do
  echo " -> ollama pull $model"
  docker exec "$CONTAINER_NAME" ollama pull "$model"
done
echo "Done."
