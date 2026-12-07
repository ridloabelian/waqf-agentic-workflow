#!/usr/bin/env bash
# WAQF Node Bootstrap & Configuration Script
# Usage: ./scripts/setup-node.sh <node-a|node-b|node-c|node-d|node-e|node-f> [--dry-run]

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

NODE=""
DRY_RUN=false

usage() {
  cat <<EOF
Usage: $0 <node-a|node-b|node-c|node-d|node-e|node-f> [--dry-run]
  node-a     Pengelolaan & Pengembangan (SS.001+002 — GMKtec NucBox)
  node-b     Penerimaan Wakaf (SS.003+004 — ASUS ROG Strix, 98GB SSD)
  node-c     Penjagaan Aset (SS.005+006 — MSI Bravo 15, 8GB RAM)
  node-d     Penyaluran Manfaat (SS.007+008 — ZenBook 14)
  node-e     Keuangan & Pelaporan (SS.009+010 — MacBook Pro M4)
  node-f     Dashboard Display (Chuwi MiniBook)
  --dry-run  Show planned setup steps without modifying the system
EOF
}

for arg in "$@"; do
  case "$arg" in
    node-a|node-b|node-c|node-d|node-e|node-f)
      NODE="$arg"
      ;;
    --dry-run)
      DRY_RUN=true
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "Unknown argument: $arg" >&2
      usage >&2
      exit 1
      ;;
  esac
done

if [ -z "${NODE}" ]; then
  echo "ERROR: Target node argument is required." >&2
  usage >&2
  exit 1
fi

run_cmd() {
  if [ "${DRY_RUN}" = "true" ]; then
    echo "[dry-run] $*"
  else
    "$@"
  fi
}

detect_pkg_manager() {
  for pm in apt-get dnf pacman brew; do
    if command -v "${pm}" >/dev/null 2>&1; then
      echo "${pm}"
      return 0
    fi
  done
  echo "unknown"
}

PKG_MGR="$(detect_pkg_manager)"
SUDO=""
if [ "$(id -u)" -ne 0 ] && command -v sudo >/dev/null 2>&1; then
  SUDO="sudo"
fi

echo "================================================================="
echo "  WAQF Node Setup: ${NODE}"
echo "  Package Manager: ${PKG_MGR} | Dry Run: ${DRY_RUN}"
echo "================================================================="

# 1. Seed .env from shared/env.example if missing
if [ ! -f "${REPO_ROOT}/.env" ]; then
  if [ -f "${REPO_ROOT}/shared/env.example" ]; then
    echo "[setup] Creating ${REPO_ROOT}/.env from shared/env.example..."
    run_cmd cp "${REPO_ROOT}/shared/env.example" "${REPO_ROOT}/.env"
    run_cmd chmod 600 "${REPO_ROOT}/.env"
  else
    echo "[setup] WARNING: shared/env.example not found." >&2
  fi
else
  echo "[setup] Existing .env found at ${REPO_ROOT}/.env (preserving)."
fi

# 2. Check / install prerequisites
install_packages() {
  if [ "${NODE}" = "node-e" ] || [ "${PKG_MGR}" = "brew" ]; then
    echo "[setup] macOS / Node E check:"
    if ! command -v docker >/dev/null 2>&1; then
      echo "[setup] Install OrbStack/Docker, Tailscale, and Ollama:"
      echo "        brew install orbstack tailscale ollama"
    fi
    return 0
  fi

  if [ "${NODE}" = "node-f" ]; then
    if ! command -v tailscale >/dev/null 2>&1; then
      echo "[setup] Tailscale not found on ${NODE}."
      case "${PKG_MGR}" in
        apt-get) echo "        Install via: curl -fsSL https://tailscale.com/install.sh | sh" ;;
        dnf)     run_cmd ${SUDO} dnf install -y tailscale ;;
        pacman)  run_cmd ${SUDO} pacman -Sy --noconfirm tailscale ;;
        *)       echo "        Install Tailscale manually for your OS." ;;
      esac
    else
      echo "[setup] Tailscale is installed."
    fi
    return 0
  fi

  local need_docker=false
  if ! command -v docker >/dev/null 2>&1 || ! docker compose version >/dev/null 2>&1; then
    need_docker=true
  fi

  if [ "${need_docker}" = "true" ]; then
    echo "[setup] Docker / Compose plugin missing; installing via ${PKG_MGR}..."
    case "${PKG_MGR}" in
      apt-get)
        run_cmd ${SUDO} apt-get update
        run_cmd ${SUDO} apt-get install -y docker.io docker-compose-v2 curl jq
        run_cmd ${SUDO} systemctl enable --now docker
        ;;
      dnf)
        run_cmd ${SUDO} dnf install -y docker docker-compose-plugin curl jq
        run_cmd ${SUDO} systemctl enable --now docker
        ;;
      pacman)
        run_cmd ${SUDO} pacman -Sy --noconfirm docker docker-compose curl jq
        run_cmd ${SUDO} systemctl enable --now docker
        ;;
      *)
        echo "[setup] Unsupported package manager '${PKG_MGR}'. Install Docker & Docker Compose v2 manually."
        ;;
    esac
  else
    echo "[setup] Docker and Docker Compose v2 are installed."
  fi

  if ! command -v tailscale >/dev/null 2>&1; then
    echo "[setup] Tailscale not detected. Install via: curl -fsSL https://tailscale.com/install.sh | sh && sudo tailscale up"
  else
    echo "[setup] Tailscale is installed."
  fi
}

install_packages

# 3. Node B 98GB SSD weekly Docker prune mitigation
if [ "${NODE}" = "node-b" ]; then
  CRON_LINE="0 3 * * 0 docker system prune -af --filter \"until=168h\" >/dev/null 2>&1"
  echo "[setup] Configuring weekly Docker prune cron for Node B (98GB SSD mitigation)..."
  if [ "${DRY_RUN}" = "true" ]; then
    echo "[dry-run] Add cron job: ${CRON_LINE}"
  elif command -v crontab >/dev/null 2>&1; then
    existing_cron="$(crontab -l 2>/dev/null || true)"
    if printf '%s\n' "${existing_cron}" | grep -Fq "docker system prune -af"; then
      echo "[setup] Weekly Docker prune cron already configured."
    else
      (printf '%s\n' "${existing_cron}"; printf '%s\n' "${CRON_LINE}") | crontab -
      echo "[setup] Weekly Docker prune cron installed."
    fi
  else
    echo "[setup] WARNING: crontab not found; add weekly prune manually: ${CRON_LINE}"
  fi
fi

# 4. Validate Docker Compose file when applicable
COMPOSE_FILE="${REPO_ROOT}/${NODE}/docker-compose.yml"
if [ -f "${COMPOSE_FILE}" ]; then
  if command -v docker >/dev/null 2>&1 && docker compose version >/dev/null 2>&1; then
    echo "[setup] Validating ${COMPOSE_FILE}..."
    docker compose -f "${COMPOSE_FILE}" config >/dev/null
    echo "[setup] Compose configuration is valid."
  else
    echo "[setup] Skipping 'docker compose config' check (Docker Compose not available on this host)."
  fi
fi

# 5. Next steps summary
echo ""
echo "[setup] Next steps for ${NODE}:"
echo "  1. Edit ${REPO_ROOT}/.env and replace all CHANGE_ME_* values."
case "${NODE}" in
  node-a)
    echo "  2. Start Node A: docker compose -f ${NODE}/docker-compose.yml up -d"
    echo "  3. Set up 6h backup cron using scripts/backup.sh."
    ;;
  node-b)
    echo "  2. Start Node B: docker compose -f ${NODE}/docker-compose.yml up -d --build"
    echo "  3. Pull light models: ./node-b/ollama/pull-models.sh"
    ;;
  node-c)
    echo "  2. Start Node C (lightweight 8GB mode): docker compose -f ${NODE}/docker-compose.yml up -d --build"
    ;;
  node-d)
    echo "  2. Start Node D: docker compose -f ${NODE}/docker-compose.yml up -d --build"
    echo "  3. Pull light models: ./node-d/ollama/pull-models.sh"
    ;;
  node-e)
    echo "  2. Start native Ollama: OLLAMA_HOST=0.0.0.0:11434 ollama serve &"
    echo "  3. Pull M4 models: ./node-e/ollama/pull-models.sh"
    echo "  4. Start 9Router + Hermes: docker compose -f ${NODE}/docker-compose.yml up -d --build"
    ;;
  node-f)
    echo "  2. Launch kiosk portal: ./node-f/dashboard/launch-kiosk.sh"
    ;;
esac
