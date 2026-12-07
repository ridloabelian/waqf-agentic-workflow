#!/usr/bin/env bash
set -euo pipefail

HERMES_HOME="${HERMES_HOME:-/opt/data}"
WAQF_PROFILE_DIR="${WAQF_PROFILE_DIR:-/opt/waqf-profile}"
WAQF_HERMES_CMD="${WAQF_HERMES_CMD:-hermes gateway}"
WAQF_SYNC_PROFILE="${WAQF_SYNC_PROFILE:-false}"
WAQF_SYNC_SKILLS="${WAQF_SYNC_SKILLS:-true}"

mkdir -p "${HERMES_HOME}" "${HERMES_HOME}/skills"

if [ -d "${WAQF_PROFILE_DIR}" ]; then
  for profile_file in config.yaml SOUL.md; do
    src="${WAQF_PROFILE_DIR}/${profile_file}"
    dst="${HERMES_HOME}/${profile_file}"
    if [ -f "${src}" ]; then
      if [ ! -f "${dst}" ] || [ "${WAQF_SYNC_PROFILE}" = "true" ]; then
        cp "${src}" "${dst}"
        echo "[waqf-hermes] Seeded ${dst} from ${src}"
      fi
    fi
  done

  if [ -d "${WAQF_PROFILE_DIR}/skills" ]; then
    if [ "${WAQF_SYNC_SKILLS}" = "true" ] || [ "${WAQF_SYNC_PROFILE}" = "true" ] || [ -z "$(ls -A "${HERMES_HOME}/skills" 2>/dev/null)" ]; then
      cp -R "${WAQF_PROFILE_DIR}/skills/." "${HERMES_HOME}/skills/"
      echo "[waqf-hermes] Synced skills into ${HERMES_HOME}/skills"
    fi
  fi
fi

# Ensure OpenAI-compatible SDKs do not fail when targeting local Ollama without auth
if [ -z "${OPENAI_API_KEY:-}" ]; then
  export OPENAI_API_KEY="ollama-local"
fi

echo "[waqf-hermes] Starting WAQF agent"
echo "  Node        : ${WAQF_NODE:-unknown}"
echo "  Role        : ${WAQF_ROLE:-unknown}"
echo "  LSP BWI     : ${LSP_BWI_SCHEMES:-unspecified}"
echo "  Mode        : ${WAQF_MODE:-standard}"
echo "  Endpoint    : ${OPENAI_BASE_URL:-unset}"
echo "  Hermes Home : ${HERMES_HOME}"

if [ -n "${OPENAI_BASE_URL:-}" ]; then
  base_trimmed="${OPENAI_BASE_URL%/}"
  ollama_root="${base_trimmed%/v1}"
  if curl -fsS --max-time 3 "${base_trimmed}/models" >/dev/null 2>&1; then
    echo "[waqf-hermes] LLM endpoint reachable (${base_trimmed}/models)"
  elif curl -fsS --max-time 3 "${ollama_root}/api/tags" >/dev/null 2>&1; then
    echo "[waqf-hermes] Ollama endpoint reachable (${ollama_root}/api/tags)"
  else
    echo "[waqf-hermes] WARNING: LLM endpoint ${OPENAI_BASE_URL} not reachable yet; continuing startup"
  fi
fi

if [ "$#" -gt 0 ]; then
  exec "$@"
fi

read -r -a cmd_parts <<< "${WAQF_HERMES_CMD}"
exec "${cmd_parts[@]}"
