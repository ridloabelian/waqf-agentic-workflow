#!/usr/bin/env bash
# WAQF Cluster Health Check Script
# Checks all 6 nodes (Tailscale MagicDNS / .env overrides) + optional service endpoints.
# Usage: ./scripts/health-check.sh [--services] [--log-file <path>] [--no-fail] [-h|--help]

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

if [ -f "${REPO_ROOT}/.env" ]; then
  set -a
  # shellcheck disable=SC1091
  source "${REPO_ROOT}/.env"
  set +a
fi

NODE_A_HOST="${NODE_A_HOST:-gmktec}"
NODE_B_HOST="${NODE_B_HOST:-rog}"
NODE_C_HOST="${NODE_C_HOST:-msi}"
NODE_D_HOST="${NODE_D_HOST:-zenbook}"
NODE_E_HOST="${NODE_E_HOST:-macbook-pro}"
NODE_F_HOST="${NODE_F_HOST:-chuwi}"
ROUTER_PORT="${ROUTER_PORT:-20128}"
LOKI_PORT="${LOKI_PORT:-3100}"

CHECK_SERVICES=false
NO_FAIL=false
LOG_FILE=""

usage() {
  cat <<EOF
Usage: $0 [--services] [--log-file <path>] [--no-fail] [-h|--help]
  --services         Probe HTTP/TCP service endpoints in addition to node reachability
  --log-file <path>  Write output to <path> as well as stdout
  --no-fail          Always exit 0 even when nodes are offline
  -h, --help         Show this help message
EOF
}

while [ "$#" -gt 0 ]; do
  case "$1" in
    --services)
      CHECK_SERVICES=true
      shift
      ;;
    --no-fail)
      NO_FAIL=true
      shift
      ;;
    --log-file)
      if [ "$#" -lt 2 ] || [ -z "$2" ]; then
        echo "ERROR: --log-file requires a path argument." >&2
        exit 1
      fi
      LOG_FILE="$2"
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

NODES=(
  "${NODE_A_HOST}:Node A:SS.001+002:Pengelolaan"
  "${NODE_B_HOST}:Node B:SS.003+004:Penerimaan"
  "${NODE_C_HOST}:Node C:SS.005+006:Penjagaan"
  "${NODE_D_HOST}:Node D:SS.007+008:Penyaluran"
  "${NODE_E_HOST}:Node E:SS.009+010:Keuangan"
  "${NODE_F_HOST}:Node F:Dashboard:Display"
)

ping_node() {
  local host="$1"
  if [ "$(uname -s)" = "Darwin" ]; then
    ping -c 1 -W 2000 "${host}" >/dev/null 2>&1
  else
    ping -c 1 -W 2 "${host}" >/dev/null 2>&1
  fi
}

check_http() {
  local label="$1"
  local url="$2"
  printf "  %-28s %-38s ... " "${label}" "${url}"
  if command -v curl >/dev/null 2>&1; then
    if curl -fsS --max-time 4 "${url}" >/dev/null 2>&1; then
      echo "OK"
      return 0
    fi
  elif command -v wget >/dev/null 2>&1; then
    if wget -qO- --timeout=4 "${url}" >/dev/null 2>&1; then
      echo "OK"
      return 0
    fi
  else
    echo "SKIP (no curl/wget)"
    return 0
  fi
  echo "UNREACHABLE"
  return 1
}

check_tcp() {
  local label="$1"
  local host="$2"
  local port="$3"
  printf "  %-28s %-38s ... " "${label}" "${host}:${port}"
  if command -v nc >/dev/null 2>&1; then
    if nc -z -w 3 "${host}" "${port}" >/dev/null 2>&1; then
      echo "OK"
      return 0
    fi
  elif timeout 3 bash -c "cat < /dev/null > /dev/tcp/${host}/${port}" 2>/dev/null; then
    echo "OK"
    return 0
  fi
  echo "UNREACHABLE"
  return 1
}

run_checks() {
  local online_count=0
  local offline_count=0
  local service_ok=0
  local service_fail=0

  echo "================================================================="
  echo "  WAQF CLUSTER HEALTH CHECK (LSP BWI Distributed Nodes)"
  echo "================================================================="
  echo "Timestamp: $(date -u '+%Y-%m-%dT%H:%M:%SZ')"
  echo ""

  for node in "${NODES[@]}"; do
    IFS=':' read -r host name schemes role <<< "${node}"
    printf "%-10s %-18s %-14s %-15s ... " "${name}" "${host}" "${schemes}" "${role}"
    if ping_node "${host}"; then
      echo "ONLINE"
      online_count=$((online_count + 1))
    else
      echo "OFFLINE"
      offline_count=$((offline_count + 1))
    fi
  done

  echo ""
  echo "-----------------------------------------------------------------"
  echo "Node Summary: ${online_count} online / ${offline_count} offline / ${#NODES[@]} total"
  echo "-----------------------------------------------------------------"

  if [ "${CHECK_SERVICES}" = "true" ]; then
    echo ""
    echo "Service Endpoints:"
    local checks=(
      "http|Node A Odoo ERP|http://${NODE_A_HOST}:8069/web/database/selector"
      "http|Node A n8n|http://${NODE_A_HOST}:5678/healthz"
      "http|Node A Grafana|http://${NODE_A_HOST}:3000/api/health"
      "http|Node A Prometheus|http://${NODE_A_HOST}:9090/-/healthy"
      "http|Node A Loki|http://${NODE_A_HOST}:${LOKI_PORT}/ready"
      "http|Node B Ollama|http://${NODE_B_HOST}:11434/api/tags"
      "tcp|Node C Mosquitto MQTT|${NODE_C_HOST}|1883"
      "http|Node D Ollama|http://${NODE_D_HOST}:11434/api/tags"
      "http|Node E Ollama|http://${NODE_E_HOST}:11434/api/tags"
      "http|Node E 9Router|http://${NODE_E_HOST}:${ROUTER_PORT}/api/health"
    )
    for item in "${checks[@]}"; do
      IFS='|' read -r kind label target extra <<< "${item}"
      if [ "${kind}" = "http" ]; then
        if check_http "${label}" "${target}"; then
          service_ok=$((service_ok + 1))
        else
          service_fail=$((service_fail + 1))
        fi
      else
        if check_tcp "${label}" "${target}" "${extra}"; then
          service_ok=$((service_ok + 1))
        else
          service_fail=$((service_fail + 1))
        fi
      fi
    done
    echo ""
    echo "Service Summary: ${service_ok} reachable / ${service_fail} unreachable"
  fi

  echo ""
  if [ "${offline_count}" -eq 0 ]; then
    echo "All LSP BWI scheme nodes operational (SS.001-SS.010)."
  else
    echo "WARNING: ${offline_count} node(s) offline."
  fi
  echo "Check complete: $(date -u '+%Y-%m-%dT%H:%M:%SZ')"

  if [ "${NO_FAIL}" = "true" ] || [ "${offline_count}" -eq 0 ]; then
    return 0
  fi
  return 1
}

if [ -n "${LOG_FILE}" ]; then
  mkdir -p "$(dirname "${LOG_FILE}")"
  rc=0
  run_checks | tee "${LOG_FILE}" || rc=$?
  exit "${rc}"
fi

run_checks
