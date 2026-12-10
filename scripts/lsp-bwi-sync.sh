#!/bin/bash
# Validate repository configs and export LSP BWI (SS.001-SS.010) readiness manifest.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
MANIFEST_OUT="${REPO_ROOT}/docs/lsp-bwi-manifest.json"

echo "=== WAQF LSP BWI Sync & Validation ==="
echo "Repo root: ${REPO_ROOT}"

PYTHONPATH="${REPO_ROOT}/orchestrator/src" python3 -m waqf_orchestrator validate-configs --repo-root "${REPO_ROOT}"
PYTHONPATH="${REPO_ROOT}/orchestrator/src" python3 -m waqf_orchestrator export-lsp-bwi --out "${MANIFEST_OUT}"

echo ""
echo "Ringkasan Kesiapan Skema LSP BWI:"
python3 - "${MANIFEST_OUT}" <<'PY'
import json
import sys
from pathlib import Path

data = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
for code, scheme in sorted(data["schemes"].items()):
    node_id = scheme["node"]
    host = data["nodes"][node_id]["resolved_host"]
    print(f"  {code} | {node_id} ({host}) | {scheme['role']:<12} | {scheme['title']}")
print(f"Total skema terverifikasi: {data['scheme_count']}")
PY
