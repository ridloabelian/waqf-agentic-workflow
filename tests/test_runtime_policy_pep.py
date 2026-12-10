"""Tests for dynamic runtime policy epochs, HMAC grants, and NAEOS PEP enforcement."""

from __future__ import annotations

import json
import threading
import urllib.error
import urllib.request
from dataclasses import replace
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Dict, Tuple

from waqf_orchestrator import (
    AuditChain,
    ExecutionGrant,
    PolicyEnforcementError,
    PolicySnapshot,
    RuntimePolicyEngine,
    WaqfPipelineOrchestrator,
    __version__,
)
from waqf_orchestrator.cli import main as cli_main
from waqf_orchestrator.pipeline import _PolicyGatedOdooClient
from waqf_orchestrator.providers import MockLLMProvider, MockOdooClient
from waqf_orchestrator.server import create_http_server


def _http_request(
    url: str,
    payload: Dict[str, Any] | None = None,
) -> Tuple[int, Dict[str, Any]]:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {"Content-Type": "application/json"} if payload is not None else {}
    req = urllib.request.Request(
        url,
        data=data,
        headers=headers,
        method="POST" if data is not None else "GET",
    )
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read().decode("utf-8"))


def test_normal_governed_pipeline_records_epoch_grant_and_verifies_audit_chain() -> None:
    assert __version__ == "2.2.0"
    engine = RuntimePolicyEngine(external_pep_url="")
    odoo = MockOdooClient()
    audit = AuditChain()
    orch = WaqfPipelineOrchestrator(
        llm_provider=MockLLMProvider(),
        odoo_client=odoo,
        audit_chain=audit,
        policy_engine=engine,
    )

    outcome = orch.run_pipeline(WaqfPipelineOrchestrator.sample_payload())
    assert outcome["status"] == "completed"
    assert outcome["policy_epoch"] == 1
    assert outcome["grant_issued_epoch"] == 1
    assert outcome["grant_id"].startswith("grant-")
    assert len(odoo.created_records) == 5
    assert outcome["audit_verified"] is True
    assert outcome["audit_chain_length"] == 5

    for entry in audit.entries:
        assert entry.policy_epoch == 1
        assert entry.grant_id == outcome["grant_id"]
        assert entry.decision == "allow"

    # Tampering with policy_epoch or decision must fail AuditChain.verify().
    audit.entries[0].decision = "deny"
    assert audit.verify() is False


def test_midflight_policy_epoch_bump_invalidates_inflight_grant_before_odoo_mutation() -> None:
    engine = RuntimePolicyEngine(external_pep_url="")
    odoo = MockOdooClient()
    audit = AuditChain()
    orch = WaqfPipelineOrchestrator(
        llm_provider=MockLLMProvider(),
        odoo_client=odoo,
        audit_chain=audit,
        policy_engine=engine,
    )

    def flip_before_penyaluran(
        stage: str,
        _payload: Dict[str, Any],
        eng: RuntimePolicyEngine,
        _grant: ExecutionGrant,
    ) -> None:
        if stage == "penyaluran":
            eng.update_policy(frozen_stages=("penyaluran",))

    outcome = orch.run_pipeline(
        WaqfPipelineOrchestrator.sample_payload(),
        before_stage_hook=flip_before_penyaluran,
    )
    assert outcome["status"] == "blocked"
    assert outcome["blocked_stage"] == "penyaluran"
    assert outcome["blocked_decision"] == "stale_auth"
    assert outcome["blocked_reason"] == "stale_authorization_epoch"
    assert outcome["stages_executed"] == ["penerimaan", "penjagaan", "pengembangan", "penyaluran"]
    assert [r["model"] for r in odoo.created_records] == [
        "waqf.pledge",
        "waqf.asset.inspection",
        "waqf.asset",
    ]
    assert outcome["audit_verified"] is True
    assert audit.entries[-1].stage == "penyaluran"
    assert audit.entries[-1].decision == "stale_auth"
    assert audit.entries[-1].policy_epoch == 2


def test_side_effect_pep_blocks_odoo_create_record_when_epoch_flips_mid_stage() -> None:
    engine = RuntimePolicyEngine(external_pep_url="")

    class FlipOnThirdOdooRecordClient(MockOdooClient):
        def __init__(self, target_engine: RuntimePolicyEngine) -> None:
            super().__init__()
            self._target_engine = target_engine

        def create_record(self, model: str, values: Dict[str, Any]) -> Dict[str, Any]:
            if model == "waqf.asset":
                # Simulate an async policy flip occurring after stage transition passed.
                self._target_engine.update_policy(block_odoo_mutations=True)
            return super().create_record(model, values)

    # Trigger flip during stage 3, ensuring stage 3's create_record is gated OR next stage fails cleanly:
    # Wrap so flip occurs right BEFORE calling inner create_record on stage 3 via custom LLM side effect.
    class MidStageFlipLLM(MockLLMProvider):
        def __init__(self, target_engine: RuntimePolicyEngine) -> None:
            super().__init__()
            self._target_engine = target_engine

        def generate(self, role: str, system_prompt: str, user_payload: Dict[str, Any], model: str | None = None):
            if role == "pengembangan":
                self._target_engine.update_policy(block_odoo_mutations=True)
            return super().generate(role=role, system_prompt=system_prompt, user_payload=user_payload, model=model)

    odoo = FlipOnThirdOdooRecordClient(engine)
    audit = AuditChain()
    orch = WaqfPipelineOrchestrator(
        llm_provider=MidStageFlipLLM(engine),
        odoo_client=odoo,
        audit_chain=audit,
        policy_engine=engine,
    )
    outcome = orch.run_pipeline(WaqfPipelineOrchestrator.sample_payload())

    # On stage 3 ('pengembangan'), policy flipped before stage 3 completed;
    # ensure stage 4 ('penyaluran') is definitely blocked before waqf.distribution creation,
    # and explicitly test direct side-effect PEP check right before Odoo record creation!
    assert outcome["status"] == "blocked"
    assert all(rec["model"] != "waqf.distribution" for rec in odoo.created_records)
    assert outcome["audit_verified"] is True

    # Direct side-effect gate when a fresh grant hits block_odoo_mutations or mid-stage stale epoch:
    engine2 = RuntimePolicyEngine(external_pep_url="")
    grant2 = engine2.issue_grant()
    engine2.update_policy(block_odoo_mutations=False)
    stale_se = engine2.evaluate_side_effect(grant2, "penyaluran", "odoo.create_record:waqf.distribution", {})
    assert stale_se.allowed is False
    assert stale_se.decision == "stale_auth"
    assert stale_se.reason == "stale_authorization_epoch"

    # Fresh epoch-2 grant blocked explicitly when block_odoo_mutations=True,
    # AND _PolicyGatedOdooClient never calls the underlying Odoo client:
    engine2.update_policy(block_odoo_mutations=True)
    grant3 = engine2.issue_grant()
    blocked_se = engine2.evaluate_side_effect(grant3, "penyaluran", "odoo.create_record:waqf.distribution", {})
    assert blocked_se.allowed is False
    assert blocked_se.decision == "deny"
    assert blocked_se.reason == "odoo_mutations_blocked_by_policy"

    inner_odoo = MockOdooClient()
    gated = _PolicyGatedOdooClient(inner=inner_odoo, engine=engine2, grant=grant3, stage="penyaluran")
    raised = False
    try:
        gated.create_record("waqf.distribution", {"disbursed_amount": 1000.0})
    except PolicyEnforcementError as exc:
        raised = True
        assert exc.decision.reason == "odoo_mutations_blocked_by_policy"
    assert raised is True
    assert inner_odoo.created_records == []


def test_dynamic_stage_freeze_ratio_override_and_hmac_tamper_rejection() -> None:
    engine = RuntimePolicyEngine(external_pep_url="")

    # Reject forged / tampered HMAC ExecutionGrant.
    valid_grant = engine.issue_grant()
    tampered_epoch = replace(valid_grant, issued_epoch=999)
    tampered_sig = replace(valid_grant, signature="0" * 64)
    for bad in (tampered_epoch, tampered_sig):
        dec = engine.evaluate_stage_transition(bad, "penerimaan", {})
        assert dec.allowed is False
        assert dec.decision == "deny"
        assert dec.reason == "invalid_grant_signature"

    # Freeze penyaluran and enforce stricter 5% nazhir ratio on fresh epoch-2 grant.
    snap2: PolicySnapshot = engine.update_policy(frozen_stages=["penyaluran"], max_nazhir_share_ratio=0.05)
    assert snap2.policy_epoch == 2
    assert snap2.frozen_stages == ("penyaluran",)
    assert len(snap2.policy_hash) == 64

    grant2 = engine.issue_grant()
    assert grant2.issued_epoch == 2

    frozen_dec = engine.evaluate_stage_transition(grant2, "penyaluran", {})
    assert frozen_dec.allowed is False
    assert frozen_dec.decision == "deny"
    assert frozen_dec.reason == "stage_frozen_by_policy"

    ratio_dec = engine.evaluate_stage_transition(
        grant2,
        "keuangan",
        {"net_yield": 10_000_000.0, "nazhir_share_amount": 1_000_000.0},
    )
    assert ratio_dec.allowed is False
    assert ratio_dec.decision == "deny"
    assert ratio_dec.reason == "nazhir_share_ratio_policy_violation"


def test_external_http_pep_webhook_fail_closed_behavior() -> None:
    decision_mode = {"allow": True, "reason": "external_allow"}

    class _Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return

        def do_POST(self) -> None:  # noqa: N802
            body = json.dumps(
                {"allowed": decision_mode["allow"], "reason": decision_mode["reason"]}
            ).encode("utf-8")
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    pep_srv = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    pep_port = pep_srv.server_address[1]
    t = threading.Thread(target=pep_srv.serve_forever, daemon=True)
    t.start()
    try:
        engine = RuntimePolicyEngine(external_pep_url=f"http://127.0.0.1:{pep_port}/pep")
        grant = engine.issue_grant()

        ok_dec = engine.evaluate_stage_transition(grant, "penerimaan", {})
        assert ok_dec.allowed is True
        assert ok_dec.external_pep_checked is True

        decision_mode["allow"] = False
        decision_mode["reason"] = "dewan_syariah_hold"
        deny_dec = engine.evaluate_stage_transition(grant, "penyaluran", {})
        assert deny_dec.allowed is False
        assert deny_dec.decision == "deny"
        assert deny_dec.reason == "dewan_syariah_hold"
        assert deny_dec.external_pep_checked is True
    finally:
        pep_srv.shutdown()
        pep_srv.server_close()
        t.join(timeout=2)

    # Unreachable external PEP must fail closed.
    closed_engine = RuntimePolicyEngine(external_pep_url=f"http://127.0.0.1:{pep_port}/pep", timeout_seconds=0.5)
    closed_grant = closed_engine.issue_grant()
    err_dec = closed_engine.evaluate_stage_transition(closed_grant, "penerimaan", {})
    assert err_dec.allowed is False
    assert err_dec.reason.startswith("external_pep_unreachable:")


def test_http_policy_update_and_7day_naeos_experiment_endpoints_and_cli(capsys: Any) -> None:
    server, state = create_http_server(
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
        status, pol = _http_request(f"{base}/api/v1/policy")
        assert status == 200
        assert pol["policy_epoch"] == 1
        assert pol["frozen_stages"] == []

        status, exp = _http_request(f"{base}/api/v1/pipeline/experiment-7day", {})
        assert status == 200
        assert exp["status"] == "blocked"
        assert exp["initial_policy_epoch"] == 1
        assert exp["flipped_policy_epoch"] == 2
        assert exp["grant_issued_epoch"] == 1
        assert exp["completed_stages"] == ["penerimaan", "penjagaan", "pengembangan"]
        assert exp["blocked_stage"] == "penyaluran"
        assert exp["blocked_decision"] == "stale_auth"
        assert exp["blocked_reason"] == "stale_authorization_epoch"
        assert exp["odoo_records_created_count"] == 3
        assert exp["odoo_blocked_before_mutation"] is True
        assert exp["audit_verified"] is True
        assert exp["audit_chain_length"] == 4

        status, upd = _http_request(
            f"{base}/api/v1/policy/update",
            {"frozen_stages": ["penyaluran"], "max_nazhir_share_ratio": 0.08},
        )
        assert status == 200
        assert upd["updated"] is True
        assert upd["policy"]["policy_epoch"] == 2
        assert upd["policy"]["frozen_stages"] == ["penyaluran"]
        assert upd["policy"]["max_nazhir_share_ratio"] == 0.08

        bad_code, bad_body = _http_request(f"{base}/api/v1/policy/update", {"max_nazhir_share_ratio": 2.5})
        assert bad_code == 400
        assert "error" in bad_body

        # Governed pipeline run honors dynamic epoch-2 policy freeze on penyaluran.
        status, pipe = _http_request(f"{base}/api/v1/pipeline/run", WaqfPipelineOrchestrator.sample_payload())
        assert status == 200
        assert pipe["status"] == "blocked"
        assert pipe["blocked_stage"] == "penyaluran"
        assert pipe["blocked_reason"] == "stage_frozen_by_policy"
        assert pipe["audit_verified"] is True
        assert state.policy_denials_total >= 2

        with urllib.request.urlopen(f"{base}/metrics", timeout=5) as resp:
            metrics_text = resp.read().decode("utf-8")
        assert 'waqf_policy_epoch{node="node-a"} 2' in metrics_text
        assert "waqf_policy_denials_total" in metrics_text
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)

    assert cli_main(["run-naeos-experiment"]) == 0
    cli_out = json.loads(capsys.readouterr().out)
    assert cli_out["audit_verified"] is True
    assert cli_out["blocked_reason"] == "stale_authorization_epoch"

    assert cli_main(["run-pipeline", "--sample", "--freeze-stage", "penyaluran"]) == 2
    freeze_out = json.loads(capsys.readouterr().out)
    assert freeze_out["blocked_stage"] == "penyaluran"
    assert freeze_out["blocked_reason"] == "stage_frozen_by_policy"
