#!/usr/bin/env bash
# Pull secondary light Ollama models for Node D (ZenBook 14 UX433FA, i7-8565U)
set -euo pipefail

CONTAINER_NAME="${OLLAMA_CONTAINER:-waqf-ollama-penyaluran}"

if ! docker ps --format '{{.Names}}' | grep -qx "${CONTAINER_NAME}"; then
  echo "[node-d] ERROR: Container '${CONTAINER_NAME}' is not running." >&2
  echo "[node-d] Start Node D first: docker compose -f node-d/docker-compose.yml up -d" >&2
  exit 1
fi

MODELS=("phi4" "qwen2.5:7b")

for model in "${MODELS[@]}"; do
  echo "[node-d] Pulling model '${model}' into ${CONTAINER_NAME}..."
  docker exec "${CONTAINER_NAME}" ollama pull "${model}"
done

echo "[node-d] Installed models:"
docker exec "${CONTAINER_NAME}" ollama list
