#!/usr/bin/env bash
# WAQF LSP BWI Scheme Synchronization & Artifact Verification Script
# Verifies all 10 LSP BWI certification schemes (SS.001-SS.010) have required
# compose, agent config, skill, workflow, and infrastructure artifacts present.
# Usage: ./scripts/lsp-bwi-sync.sh [--check] [--json <output-path>] [-h|--help]

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

CHECK_MODE=false
JSON_OUTPUT=""

usage() {
  cat <<EOF
Usage: $0 [--check] [--json <output-path>] [-h|--help]
  --check              Exit with non-zero status if any LSP BWI artifact is missing
  --json <output-path> Write machine-readable JSON verification report to <output-path>
EOF
}

while [ "$#" -gt 0 ]; do
  case "$1" in
    --check)
      CHECK_MODE=true
      shift
      ;;
    --json)
      if [ "$#" -lt 2 ] || [ -z "$2" ]; then
        echo "ERROR: --json requires an output path." >&2
        exit 1
      fi
      JSON_OUTPUT="$2"
      shift 2
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "Unknown option: $1" >&2
      usage >&2
      exit 1
      ;;
  esac
done

SCHEME_SPECS=(
  "SS.001|node-a|Pengelolaan & Pengembangan (Perencanaan)|node-a/docker-compose.yml,node-a/odoo/config/odoo.conf,node-a/n8n/workflows/ss001-ss002-investment-asset-monitoring.json,node-a/monitoring/prometheus.yml"
  "SS.002|node-a|Pengelolaan & Pengembangan (Pelaksanaan)|node-a/docker-compose.yml,node-a/odoo/config/odoo.conf,node-a/n8n/workflows/ss001-ss002-investment-asset-monitoring.json,node-a/monitoring/prometheus.yml"
  "SS.003|node-b|Penerimaan Wakaf (Perencanaan)|node-b/docker-compose.yml,node-b/hermes/config/config.yaml,node-b/hermes/config/SOUL.md,node-b/hermes/config/skills/ss003-ss004-penerimaan.md,node-a/n8n/workflows/ss003-ss004-wakif-intake-pipeline.json"
  "SS.004|node-b|Penerimaan Wakaf (Pelaksanaan)|node-b/docker-compose.yml,node-b/hermes/config/config.yaml,node-b/hermes/config/SOUL.md,node-b/hermes/config/skills/ss003-ss004-penerimaan.md,node-a/n8n/workflows/ss003-ss004-wakif-intake-pipeline.json"
  "SS.005|node-c|Penjagaan Harta Benda Wakaf (Perencanaan)|node-c/docker-compose.yml,node-c/hermes/config/config.yaml,node-c/hermes/config/SOUL.md,node-c/hermes/config/skills/ss005-ss006-penjagaan.md,node-c/mosquitto/config/mosquitto.conf"
  "SS.006|node-c|Penjagaan Harta Benda Wakaf (Pelaksanaan)|node-c/docker-compose.yml,node-c/hermes/config/config.yaml,node-c/hermes/config/SOUL.md,node-c/hermes/config/skills/ss005-ss006-penjagaan.md,node-c/mosquitto/config/mosquitto.conf"
  "SS.007|node-d|Penyaluran Manfaat (Perencanaan)|node-d/docker-compose.yml,node-d/hermes/config/config.yaml,node-d/hermes/config/SOUL.md,node-d/hermes/config/skills/ss007-ss008-penyaluran.md,node-a/n8n/workflows/ss007-ss008-benefit-distribution.json"
  "SS.008|node-d|Penyaluran Manfaat (Pelaksanaan)|node-d/docker-compose.yml,node-d/hermes/config/config.yaml,node-d/hermes/config/SOUL.md,node-d/hermes/config/skills/ss007-ss008-penyaluran.md,node-a/n8n/workflows/ss007-ss008-benefit-distribution.json"
  "SS.009|node-e|Keuangan Lembaga Pengelola (Kinerja L9)|node-e/docker-compose.yml,node-e/hermes/config/config.yaml,node-e/hermes/config/SOUL.md,node-e/hermes/config/skills/ss009-ss010-keuangan.md,node-e/9router/routes.example.json"
  "SS.010|node-e|Keuangan Lembaga Pengelola (Laporan L9)|node-e/docker-compose.yml,node-e/hermes/config/config.yaml,node-e/hermes/config/SOUL.md,node-e/hermes/config/skills/ss009-ss010-keuangan.md,node-e/9router/routes.example.json"
)

echo "================================================================================"
echo "  WAQF — LSP BWI Certification Scheme Coverage Check (SS.001 - SS.010)"
echo "================================================================================"
printf "%-8s %-8s %-44s %-8s %s\n" "SCHEME" "NODE" "DOMAIN" "STATUS" "ARTIFACTS"
echo "--------------------------------------------------------------------------------"

TOTAL_SCHEMES=0
PASSING_SCHEMES=0
MISSING_TOTAL=0
JSON_ITEMS="[]"

for spec in "${SCHEME_SPECS[@]}"; do
  IFS='|' read -r code node domain files_csv <<< "${spec}"
  TOTAL_SCHEMES=$((TOTAL_SCHEMES + 1))

  IFS=',' read -r -a required_files <<< "${files_csv}"
  total_files="${#required_files[@]}"
  present_files=0
  missing_list=()

  for rel_path in "${required_files[@]}"; do
    if [ -e "${REPO_ROOT}/${rel_path}" ]; then
      present_files=$((present_files + 1))
    else
      missing_list+=("${rel_path}")
      MISSING_TOTAL=$((MISSING_TOTAL + 1))
    fi
  done

  if [ "${#missing_list[@]}" -eq 0 ]; then
    status="OK"
    PASSING_SCHEMES=$((PASSING_SCHEMES + 1))
  else
    status="MISSING"
  fi

  printf "%-8s %-8s %-44s %-8s %d/%d\n" "${code}" "${node}" "${domain}" "${status}" "${present_files}" "${total_files}"
  if [ "${#missing_list[@]}" -gt 0 ]; then
    for m in "${missing_list[@]}"; do
      echo "         -> missing: ${m}"
    done
  fi

  if [ -n "${JSON_OUTPUT}" ] && command -v jq >/dev/null 2>&1; then
    missing_json="[]"
    if [ "${#missing_list[@]}" -gt 0 ]; then
      missing_json=$(printf '%s\n' "${missing_list[@]}" | jq -R . | jq -s .)
    fi
    JSON_ITEMS=$(jq -c \
      --arg code "${code}" \
      --arg node "${node}" \
      --arg domain "${domain}" \
      --arg status "${status}" \
      --argjson present "${present_files}" \
      --argjson total "${total_files}" \
      --argjson missing "${missing_json}" \
      '. + [{scheme: $code, node: $node, domain: $domain, status: $status, artifacts_present: $present, artifacts_total: $total, missing: $missing}]' \
      <<< "${JSON_ITEMS}")
  fi
done

echo "--------------------------------------------------------------------------------"
echo "Result: ${PASSING_SCHEMES}/${TOTAL_SCHEMES} schemes complete (${MISSING_TOTAL} missing artifact(s))"

if [ -n "${JSON_OUTPUT}" ]; then
  if ! command -v jq >/dev/null 2>&1; then
    echo "ERROR: jq is required for --json output." >&2
    exit 1
  fi
  mkdir -p "$(dirname "${JSON_OUTPUT}")"
  jq -n \
    --arg generated_at "$(date -u '+%Y-%m-%dT%H:%M:%SZ')" \
    --argjson total "${TOTAL_SCHEMES}" \
    --argjson passing "${PASSING_SCHEMES}" \
    --argjson missing_artifacts "${MISSING_TOTAL}" \
    --argjson schemes "${JSON_ITEMS}" \
    '{generated_at: $generated_at, total_schemes: $total, passing_schemes: $passing, missing_artifacts: $missing_artifacts, schemes: $schemes}' \
    > "${JSON_OUTPUT}"
  echo "JSON report written to ${JSON_OUTPUT}"
fi

if [ "${CHECK_MODE}" = "true" ] && [ "${MISSING_TOTAL}" -gt 0 ]; then
  exit 1
fi
