"""Tests for cryptographic waqf-governance-anchor-v1 Merkle bundle export & verifier."""

from __future__ import annotations

import copy
import hashlib
import json
import threading
import urllib.request
from pathlib import Path
from typing import Any, Dict

from waqf_orchestrator import (
    AuditChain,
    GOVERNANCE_ANCHOR_CONTRACT,
    RuntimePolicyEngine,
    WaqfPipelineOrchestrator,
    compute_governance_bundle_digest,
    compute_sub_ledger_merkle_root,
    export_governance_anchor_bundle,
    verify_governance_anchor_bundle,
)
from waqf_orchestrator.cli import main as cli_main
from waqf_orchestrator.providers import MockLLMProvider, MockOdooClient
from waqf_orchestrator.server import create_http_server


def _http_json(url: str, payload: Dict[str, Any] | None = None) -> Dict[str, Any]:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {"Content-Type": "application/json"} if payload is not None else {}
    req = urllib.request.Request(
        url,
        data=data,
        headers=headers,
        method="POST" if data is not None else "GET",
    )
    with urllib.request.urlopen(req, timeout=5) as resp:
        return json.loads(resp.read().decode("utf-8"))


def test_merkle_root_matches_exact_five_cross_repo_vectors() -> None:
    expected = {
        0: "2e1cfa82b035c26cbbbdae632cea070514eb8b773f616aaeaf668e2f0be8f10d",
        1: "0297e5cfd9bd9c73a9935e749ae749d131ad3c5e0163bd562d3dc5d083b12fbc",
        2: "32b096fec2755d219e635723e83fa9a289e822236559004eeaa6754dc02b5825",
        3: "e81e0b7d6a89f32e8b27c0353a05991aefd0b9a9422d259920aebde38790b29a",
        5: "37bca5d6654f9fe1c73f1ce4b00743ed39dc6d9268c2503b10813b9423467a96",
    }
    for n, expected_root in expected.items():
        hashes = [hashlib.sha256(f"rec-{i}".encode("utf-8")).hexdigest() for i in range(n)]
        assert compute_sub_ledger_merkle_root(hashes) == expected_root


def test_export_and_verify_full_pipeline_governance_bundle_plus_tamper_checks() -> None:
    engine = RuntimePolicyEngine(external_pep_url="")
    audit = AuditChain()
    orch = WaqfPipelineOrchestrator(
        llm_provider=MockLLMProvider(),
        odoo_client=MockOdooClient(),
        audit_chain=audit,
        policy_engine=engine,
    )
    res = orch.run_pipeline(WaqfPipelineOrchestrator.sample_payload())
    assert res["status"] == "completed"

    bundle = export_governance_anchor_bundle(
        audit_chain=audit,
        policy_snapshot=engine.current_snapshot(),
        node_id="node-a",
    )
    assert bundle["contract"] == GOVERNANCE_ANCHOR_CONTRACT
    assert bundle["entry_count"] == 5
    assert bundle["head_record_hash"] == audit.entries[-1].record_hash

    verification = verify_governance_anchor_bundle(bundle)
    assert verification["valid"] is True, verification["errors"]
    assert verification["errors"] == []

    # 1. Modified entry fails record_hash & head verification.
    tampered_entry = copy.deepcopy(bundle)
    tampered_entry["entries"][0]["status"] = "tampered"
    res_entry = verify_governance_anchor_bundle(tampered_entry)
    assert res_entry["valid"] is False
    assert any("record_hash" in err for err in res_entry["errors"])

    # 2. Wrong Merkle root fails verification.
    tampered_merkle = copy.deepcopy(bundle)
    tampered_merkle["sub_ledger_merkle_root"] = "f" * 64
    res_merkle = verify_governance_anchor_bundle(tampered_merkle)
    assert res_merkle["valid"] is False
    assert any("sub_ledger_merkle_root" in err for err in res_merkle["errors"])

    # 3. Wrong bundle_digest fails verification.
    tampered_digest = copy.deepcopy(bundle)
    tampered_digest["bundle_digest"] = "0" * 64
    res_digest = verify_governance_anchor_bundle(tampered_digest)
    assert res_digest["valid"] is False
    assert any("bundle_digest" in err for err in res_digest["errors"])

    # 4. Frozen stage executed with status "ok" at the same policy_epoch must fail.
    frozen_chain = AuditChain()
    frozen_engine = RuntimePolicyEngine(external_pep_url="")
    snap_frozen = frozen_engine.update_policy(frozen_stages=["penyaluran"])
    frozen_chain.append(
        stage="penyaluran",
        node="node-d",
        schemes=["SS.007", "SS.008"],
        status="ok",
        payload={"bypass": True},
        policy_epoch=snap_frozen.policy_epoch,
        grant_id="grant-test",
        decision="allow",
    )
    frozen_bundle = export_governance_anchor_bundle(frozen_chain, snap_frozen, node_id="node-d")
    res_frozen = verify_governance_anchor_bundle(frozen_bundle)
    assert res_frozen["valid"] is False
    assert any("frozen stage" in err for err in res_frozen["errors"])

    # 5. UU 41/2004 Nazhir ratio > 10% and unsubsidized MDR violations fail bundle verification.
    bad_policy_bundle = copy.deepcopy(bundle)
    bad_policy_bundle["policy_snapshot"]["max_nazhir_share_ratio"] = 0.15
    bad_policy_bundle["policy_snapshot"]["require_full_mdr_subsidy"] = False
    bad_policy_bundle["bundle_digest"] = compute_governance_bundle_digest(
        bundle_id=bad_policy_bundle["bundle_id"],
        contract=bad_policy_bundle["contract"],
        entry_count=bad_policy_bundle["entry_count"],
        genesis_hash=bad_policy_bundle["genesis_hash"],
        head_record_hash=bad_policy_bundle["head_record_hash"],
        node_id=bad_policy_bundle["node_id"],
        policy_epoch=bad_policy_bundle["policy_snapshot"]["policy_epoch"],
        policy_hash=bad_policy_bundle["policy_snapshot"]["policy_hash"],
        sub_ledger_merkle_root=bad_policy_bundle["sub_ledger_merkle_root"],
    )
    res_policy = verify_governance_anchor_bundle(bad_policy_bundle)
    assert res_policy["valid"] is False
    assert any("UU 41/2004" in err for err in res_policy["errors"])
    assert any("require_full_mdr_subsidy" in err for err in res_policy["errors"])


def test_http_audit_anchor_bundle_and_cli_export(tmp_path: Path, capsys: Any) -> None:
    server, _ = create_http_server(
        host="127.0.0.1",
        port=0,
        node_id="node-a",
        role="pengembangan",
        llm_provider=MockLLMProvider(),
        odoo_client=MockOdooClient(),
        policy_engine=RuntimePolicyEngine(external_pep_url=""),
    )
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{port}"

    try:
        pipe_res = _http_json(f"{base}/api/v1/pipeline/run", WaqfPipelineOrchestrator.sample_payload())
        assert pipe_res["status"] == "completed"

        bundle = _http_json(f"{base}/api/v1/audit/anchor-bundle")
        assert bundle["contract"] == GOVERNANCE_ANCHOR_CONTRACT
        assert bundle["node_id"] == "node-a"
        assert bundle["entry_count"] == 5

        verified = _http_json(f"{base}/api/v1/audit/verify-bundle", bundle)
        assert verified["valid"] is True
        assert verified["errors"] == []

        tampered = copy.deepcopy(bundle)
        tampered["sub_ledger_merkle_root"] = "a" * 64
        failed = _http_json(f"{base}/api/v1/audit/verify-bundle", tampered)
        assert failed["valid"] is False
        assert len(failed["errors"]) >= 1
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)

    # CLI stdout export
    assert cli_main(["export-anchor-bundle", "--run-demo"]) == 0
    stdout_bundle = json.loads(capsys.readouterr().out)
    assert stdout_bundle["contract"] == GOVERNANCE_ANCHOR_CONTRACT
    assert stdout_bundle["entry_count"] == 5
    assert verify_governance_anchor_bundle(stdout_bundle)["valid"] is True

    # CLI --output + verify-anchor-bundle
    out_file = tmp_path / "anchor-bundle.json"
    assert cli_main(["export-anchor-bundle", "--run-demo", "--output", str(out_file)]) == 0
    capsys.readouterr()
    assert out_file.is_file()
    assert cli_main(["verify-anchor-bundle", "--input", str(out_file)]) == 0
    ver_out = json.loads(capsys.readouterr().out)
    assert ver_out["valid"] is True
