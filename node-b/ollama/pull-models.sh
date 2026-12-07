#!/usr/bin/env bash
# Pull light Ollama models for Node B (ASUS ROG Strix — 98GB SSD constrained)
set -euo pipefail

CONTAINER_NAME="${OLLAMA_CONTAINER:-waqf-ollama-penerimaan}"
MIN_FREE_GB=15
FULL_MODE=false
FORCE=false

for arg in "$@"; do
  case "$arg" in
    --full) FULL_MODE=true ;;
    --force) FORCE=true ;;
    -h|--help)
      echo "Usage: $0 [--full] [--force]"
      echo "  --full   Also pull phi4 (14B) in addition to qwen2.5:7b and phi4-mini"
      echo "  --force  Proceed even if free disk space is below ${MIN_FREE_GB} GB"
      exit 0
      ;;
    *)
      echo "Unknown option: $arg" >&2
      exit 1
      ;;
  esac
done

avail_kb=$(df -Pk / | awk 'NR==2 {print $4}')
avail_gb=$((avail_kb / 1024 / 1024))
echo "[node-b] Root filesystem free space: ${avail_gb} GB (threshold: ${MIN_FREE_GB} GB)"

if [ "${avail_gb}" -lt "${MIN_FREE_GB}" ] && [ "${FORCE}" != "true" ]; then
  echo "[node-b] ERROR: Free disk space (${avail_gb} GB) is below ${MIN_FREE_GB} GB on 98GB SSD." >&2
  echo "[node-b] Run 'docker system prune -af' first or pass --force to override." >&2
  exit 1
fi

if ! docker ps --format '{{.Names}}' | grep -qx "${CONTAINER_NAME}"; then
  echo "[node-b] ERROR: Container '${CONTAINER_NAME}' is not running." >&2
  echo "[node-b] Start Node B first: docker compose -f node-b/docker-compose.yml up -d" >&2
  exit 1
fi

MODELS=("qwen2.5:7b" "phi4-mini")
if [ "${FULL_MODE}" = "true" ]; then
  MODELS+=("phi4")
fi

for model in "${MODELS[@]}"; do
  echo "[node-b] Pulling model '${model}' into ${CONTAINER_NAME}..."
  docker exec "${CONTAINER_NAME}" ollama pull "${model}"
done

echo "[node-b] Installed models:"
docker exec "${CONTAINER_NAME}" ollama list
