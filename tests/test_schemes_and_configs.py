from __future__ import annotations

import subprocess
from pathlib import Path

import pytest
import yaml

from waqf_orchestrator.schemes import (
    CLUSTER_NODES,
    FAILOVER_MAP,
    LSP_BWI_SCHEMES,
    export_manifest_dict,
    get_scheme,
    get_schemes_for_role,
    resolve_target_node,
)
from waqf_orchestrator.validator import validate_repository

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_all_ten_lsp_bwi_schemes_registered() -> None:
    expected_codes = [f"SS.{i:03d}" for i in range(1, 11)]
    assert sorted(LSP_BWI_SCHEMES.keys()) == expected_codes
    assert get_scheme("ss.009").level == 9
    assert get_scheme("SS.010").node == "node-e"
    assert len(get_schemes_for_role("penerimaan")) == 2


def test_cluster_nodes_and_failover_rules() -> None:
    assert set(CLUSTER_NODES.keys()) == {"node-a", "node-b", "node-c", "node-d", "node-e", "node-f"}
    assert set(FAILOVER_MAP.keys()) == set(CLUSTER_NODES.keys())
    assert CLUSTER_NODES["node-c"].lightweight_only is True
    assert CLUSTER_NODES["node-c"].supports_ollama is False

    node, failovered, _ = resolve_target_node("node-e", offline_nodes=[])
    assert (node, failovered) == ("node-e", False)

    fb_node, fb_flag, impact = resolve_target_node("node-e", offline_nodes=["node-e"])
    assert fb_node == "node-d"
    assert fb_flag is True
    assert impact

    sec_node, sec_flag, _ = resolve_target_node("node-e", offline_nodes=["node-e", "node-d"])
    assert sec_node == "node-b"
    assert sec_flag is True

    manifest = export_manifest_dict()
    assert manifest["scheme_count"] == 10


def test_repository_configs_and_mounts_valid() -> None:
    report = validate_repository(REPO_ROOT)
    assert report.passed, f"Repository validation failed: {report.errors}"
    assert len(report.checked_files) >= 25


def test_compose_architectural_invariants() -> None:
    node_a = yaml.safe_load((REPO_ROOT / "node-a" / "docker-compose.yml").read_text(encoding="utf-8"))
    assert "version" not in node_a
    assert "odoo:19" in str(node_a["services"]["odoo"]["image"])
    assert "waqf_n8n" in str(node_a["services"]["n8n"]["environment"]["DB_POSTGRESDB_DATABASE"])

    node_c = yaml.safe_load((REPO_ROOT / "node-c" / "docker-compose.yml").read_text(encoding="utf-8"))
    assert "ollama" not in node_c["services"]
    assert node_c["services"]["hermes-penjagaan"]["deploy"]["resources"]["limits"]["memory"]
    assert node_c["services"]["hermes-penjagaan"]["environment"]["HERMES_MODE"] == "lightweight"


def test_github_workflows_sanitized() -> None:
    workflows_dir = REPO_ROOT / ".github" / "workflows"
    for wf in sorted(workflows_dir.glob("*.yml")):
        text = wf.read_text(encoding="utf-8")
        assert "ridloabelian/waqf-agentic-workflow" not in text, f"Stale repo URL in {wf.name}"
    node_c_wf = (workflows_dir / "deploy-node-c.yml").read_text(encoding="utf-8")
    assert "curl -s http://100.65.222.9:1883" not in node_c_wf
    assert "/dev/tcp/" in node_c_wf


def test_shell_scripts_syntax_valid() -> None:
    scripts = sorted(REPO_ROOT.glob("scripts/*.sh")) + [
        REPO_ROOT / "node-a" / "postgres" / "init-databases.sh",
        REPO_ROOT / "node-d" / "ollama" / "pull-models.sh",
        REPO_ROOT / "node-e" / "ollama" / "pull-models.sh",
        REPO_ROOT / "node-e" / "setup-macos.sh",
        REPO_ROOT / "node-f" / "dashboard" / "launch-kiosk.sh",
    ]
    for script in scripts:
        proc = subprocess.run(["bash", "-n", str(script)], capture_output=True, text=True, check=False)
        assert proc.returncode == 0, f"bash -n failed for {script}: {proc.stderr}"


def test_no_private_tailnet_domain_leaked() -> None:
    for path in list(REPO_ROOT.rglob("*.md")) + list(REPO_ROOT.rglob("*.conf")) + list(REPO_ROOT.rglob("*.example")):
        if ".git" in path.parts:
            continue
        assert "tail55b8e3.ts.net" not in path.read_text(encoding="utf-8"), f"Private tailnet found in {path}"
