#!/bin/bash
# WAQF Cluster Health Check Script
# Checks all 6 Tailscale nodes and LSP BWI services (SS.001-SS.010).

set -uo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

if [ -f "${REPO_ROOT}/.env" ]; then
  set -a
  # shellcheck disable=SC1091
  source "${REPO_ROOT}/.env"
  set +a
fi

MODE="ping"
LOG_FILE="health-check.log"
USE_LOG=1
STRICT=0

usage() {
  cat <<'EOF'
Usage: ./scripts/health-check.sh [OPTIONS]

Options:
  --mode ping|services|all   Check mode (default: ping)
  --log <file>               Write output to <file> (default: health-check.log)
  --no-log                   Disable log file creation
  --strict                   Exit with non-zero status if any node or service is down
  --help                     Show this help message
EOF
}

while [ $# -gt 0 ]; do
  case "$1" in
    --mode)
      MODE="${2:-}"
      shift 2
      ;;
    --log)
      LOG_FILE="${2:-health-check.log}"
      USE_LOG=1
      shift 2
      ;;
    --no-log)
      USE_LOG=0
      shift
      ;;
    --strict)
      STRICT=1
      shift
      ;;
    --help|-h)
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

case "$MODE" in
  ping|services|all) ;;
  *)
    echo "Invalid --mode '$MODE'. Use ping, services, or all." >&2
    exit 1
    ;;
esac

NODE_A_HOST="${NODE_A_HOST:-100.101.211.85}"
NODE_B_HOST="${NODE_B_HOST:-100.71.78.45}"
NODE_C_HOST="${NODE_C_HOST:-100.65.222.9}"
NODE_D_HOST="${NODE_D_HOST:-100.115.177.88}"
NODE_E_HOST="${NODE_E_HOST:-100.86.164.2}"
NODE_F_HOST="${NODE_F_HOST:-100.109.244.60}"

NODES=(
  "${NODE_A_HOST}:Node A (gmktec):SS.001+002:Pengelolaan"
  "${NODE_B_HOST}:Node B (rog):SS.003+004:Penerimaan"
  "${NODE_C_HOST}:Node C (msi):SS.005+006:Penjagaan"
  "${NODE_D_HOST}:Node D (zenbook):SS.007+008:Penyaluran"
  "${NODE_E_HOST}:Node E (macbook):SS.009+010:Keuangan"
  "${NODE_F_HOST}:Node F (chuwi):Dashboard:Display"
)

check_http() {
  local label="$1"
  local url="$2"
  printf "  %-32s (%s) ... " "$label" "$url"
  if command -v curl >/dev/null 2>&1 && curl -fsS --max-time 3 "$url" >/dev/null 2>&1; then
    echo "OK"
    SERVICE_OK=$((SERVICE_OK + 1))
  else
    echo "FAIL"
    SERVICE_FAIL=$((SERVICE_FAIL + 1))
  fi
}

check_tcp() {
  local label="$1"
  local host="$2"
  local port="$3"
  printf "  %-32s (%s:%s) ... " "$label" "$host" "$port"
  if timeout 2 bash -c "</dev/tcp/${host}/${port}" >/dev/null 2>&1; then
    echo "OK"
    SERVICE_OK=$((SERVICE_OK + 1))
  else
    echo "FAIL"
    SERVICE_FAIL=$((SERVICE_FAIL + 1))
  fi
}

run_checks() {
  local ONLINE_COUNT=0
  local OFFLINE_COUNT=0
  SERVICE_OK=0
  SERVICE_FAIL=0

  echo "================================================================="
  echo "  WAQF CLUSTER HEALTH CHECK (LSP BWI SS.001-SS.010)"
  echo "================================================================="
  echo "Timestamp : $(date -u '+%Y-%m-%dT%H:%M:%SZ')"
  echo "Mode      : ${MODE}"
  echo ""

  if [ "$MODE" = "ping" ] || [ "$MODE" = "all" ]; then
    echo "[1] Tailscale Node Reachability"
    for node in "${NODES[@]}"; do
      IFS=':' read -r ip name schemes role <<< "$node"
      printf "  %-18s %-15s %-12s %-14s ... " "$name" "$ip" "$schemes" "$role"
      if ping -c 1 -W 2 "$ip" >/dev/null 2>&1; then
        echo "ONLINE"
        ONLINE_COUNT=$((ONLINE_COUNT + 1))
      else
        echo "OFFLINE"
        OFFLINE_COUNT=$((OFFLINE_COUNT + 1))
      fi
    done
    echo ""
    echo "Node Summary: ${ONLINE_COUNT} online / ${OFFLINE_COUNT} offline / ${#NODES[@]} total"
    echo ""
  fi

  if [ "$MODE" = "services" ] || [ "$MODE" = "all" ]; then
    echo "[2] Service & Agent Endpoint Checks"
    check_http "Node A Odoo 19" "http://${NODE_A_HOST}:8069/web/health"
    check_http "Node A N8N" "http://${NODE_A_HOST}:5678/healthz"
    check_http "Node A Grafana" "http://${NODE_A_HOST}:3000/api/health"
    check_http "Node A Loki" "http://${NODE_A_HOST}:3100/ready"
    check_http "Node A Agent (SS.001+002)" "http://${NODE_A_HOST}:8101/health"
    check_http "Node B Agent (SS.003+004)" "http://${NODE_B_HOST}:8102/health"
    check_http "Node B Ollama Light" "http://${NODE_B_HOST}:11434/api/tags"
    check_http "Node C Agent (SS.005+006)" "http://${NODE_C_HOST}:8103/health"
    check_tcp  "Node C MQTT Broker" "${NODE_C_HOST}" "1883"
    check_http "Node D Agent (SS.007+008)" "http://${NODE_D_HOST}:8104/health"
    check_http "Node D Ollama Secondary" "http://${NODE_D_HOST}:11434/api/tags"
    check_http "Node E Agent (SS.009+010)" "http://${NODE_E_HOST}:8105/health"
    check_http "Node E Ollama Primary" "http://${NODE_E_HOST}:11434/api/tags"
    echo ""
    echo "Service Summary: ${SERVICE_OK} OK / ${SERVICE_FAIL} FAIL"
    echo ""
  fi

  if [ "$STRICT" -eq 1 ] && { [ "$OFFLINE_COUNT" -gt 0 ] || [ "$SERVICE_FAIL" -gt 0 ]; }; then
    echo "Health check failed in strict mode."
    return 1
  fi
  return 0
}

if [ "$USE_LOG" -eq 1 ]; then
  run_checks | tee "$LOG_FILE"
  exit "${PIPESTATUS[0]}"
else
  run_checks
fi
