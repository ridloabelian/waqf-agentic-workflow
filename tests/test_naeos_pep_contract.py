"""Contract tests for NAEOS protocol_version='1' PEP adapter and Scenarios A-E."""

from __future__ import annotations

import json
import math
import threading
import time
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Dict, List

import pytest

from waqf_orchestrator import (
    NAEOS_PEP_PROTOCOL_VERSION,
    AuditChain,
    NaeosPepAdapter,
    NaeosPepRequest,
    NaeosPepResponse,
    PolicyEnforcementError,
    RuntimePolicyEngine,
    WaqfPipelineOrchestrator,
    compute_payload_digest,
    reconcile_pep_with_audit_chain,
    sanitize_digest_only_context,
)
from waqf_orchestrator.pipeline import _PolicyGatedOdooClient
from waqf_orchestrator.providers import MockLLMProvider, MockOdooClient


def _allow_evaluator(req: NaeosPepRequest) -> Dict[str, Any]:
    return {
        "protocol_version": NAEOS_PEP_PROTOCOL_VERSION,
        "decision_id": f"naeos-allow-{req.stage}",
        "decision": "allow",
        "reason_code": "policy_allow",
        "policy_version": req.policy_version,
        "grant_status": "valid",
        "evaluated_at": "2026-12-11T05:30:00Z",
    }


def _make_sample_request(
    *,
    stage: str = "penyaluran",
    policy_version: Any = 1,
    protocol_version: str = NAEOS_PEP_PROTOCOL_VERSION,
    context: Dict[str, Any] | None = None,
) -> NaeosPepRequest:
    return NaeosPepRequest(
        workflow_run_id="run-test-001",
        node_id="node-d",
        subject={"role": stage, "node": "node-d"},
        action="odoo.create_record:waqf.distribution",
        resource={"system": "odoo", "model": "waqf.distribution"},
        stage=stage,
        policy_version=policy_version,
        grant_id="grant-test-001",
        context=context
        if context is not None
        else {"payload_digest": compute_payload_digest({"amount": 1_000_000})},
        protocol_version=protocol_version,
    )


def test_scenario_a_baseline_governed_workflow_with_external_pep_allow() -> None:
    engine = RuntimePolicyEngine(external_pep_url="")
    odoo = MockOdooClient()
    audit = AuditChain()
    adapter = NaeosPepAdapter(evaluator=_allow_evaluator)
    orch = WaqfPipelineOrchestrator(
        llm_provider=MockLLMProvider(),
        odoo_client=odoo,
        audit_chain=audit,
        policy_engine=engine,
        external_pep=adapter,
    )

    outcome = orch.run_pipeline(WaqfPipelineOrchestrator.sample_payload(), workflow_run_id="run-scen-a")
    assert outcome["status"] == "completed"
    assert outcome["workflow_run_id"] == "run-scen-a"
    assert len(odoo.created_records) == 5
    assert len(adapter.decisions) == 5
    assert outcome["audit_verified"] is True
    assert len(outcome["external_pep_decisions"]) == 5

    for rec in adapter.decisions:
        assert "payload_digest" in rec["request"]["context"]
        assert rec["request"]["context"]["payload_digest"].startswith("sha256:")
        assert rec["decision"] == "allow"

    recon = reconcile_pep_with_audit_chain(adapter.decisions, audit)
    assert recon["reconciled"] is True
    assert recon["matched_count"] == 5
    assert recon["unmatched_decision_count"] == 0
    assert recon["workflow_run_ids"] == ["run-scen-a"]


def test_scenario_b_policy_deny_blocks_before_mock_odoo_side_effect() -> None:
    engine = RuntimePolicyEngine(external_pep_url="")
    odoo = MockOdooClient()
    audit = AuditChain()

    def deny_penyaluran(req: NaeosPepRequest) -> Dict[str, Any]:
        if req.stage == "penyaluran":
            return {
                "protocol_version": "1",
                "decision_id": "naeos-deny-penyaluran",
                "decision": "deny",
                "reason_code": "naeos_disbursement_hold",
                "policy_version": req.policy_version,
                "grant_status": "valid",
                "evaluated_at": "2026-12-11T05:31:00Z",
            }
        return _allow_evaluator(req)

    adapter = NaeosPepAdapter(evaluator=deny_penyaluran)
    orch = WaqfPipelineOrchestrator(
        llm_provider=MockLLMProvider(),
        odoo_client=odoo,
        audit_chain=audit,
        policy_engine=engine,
        external_pep=adapter,
    )

    outcome = orch.run_pipeline(WaqfPipelineOrchestrator.sample_payload(), workflow_run_id="run-scen-b")
    assert outcome["status"] == "blocked"
    assert outcome["blocked_stage"] == "penyaluran"
    assert outcome["blocked_reason"] == "naeos_disbursement_hold"
    assert all(rec["model"] != "waqf.distribution" for rec in odoo.created_records)
    assert len(odoo.created_records) == 3

    recon = reconcile_pep_with_audit_chain(adapter.decisions, audit)
    assert recon["reconciled"] is True
    assert recon["matched_count"] == 4
    assert recon["matched_records"][-1]["pep_decision"] == "deny"
    assert recon["matched_records"][-1]["audit_status"] == "blocked"


def test_scenario_c_midflight_epoch_bump_rejects_stale_grant_before_mutation() -> None:
    engine = RuntimePolicyEngine(external_pep_url="")
    odoo = MockOdooClient()
    audit = AuditChain()
    adapter = NaeosPepAdapter(evaluator=_allow_evaluator)
    orch = WaqfPipelineOrchestrator(
        llm_provider=MockLLMProvider(),
        odoo_client=odoo,
        audit_chain=audit,
        policy_engine=engine,
        external_pep=adapter,
    )

    flipped = False

    def bump_before_penyaluran(
        stage: str,
        _payload: Dict[str, Any],
        eng: RuntimePolicyEngine,
        _grant: Any,
    ) -> None:
        nonlocal flipped
        if stage == "penyaluran" and not flipped:
            eng.update_policy(frozen_stages=("keuangan",))
            flipped = True

    outcome = orch.run_pipeline(
        WaqfPipelineOrchestrator.sample_payload(),
        before_stage_hook=bump_before_penyaluran,
        workflow_run_id="run-scen-c",
    )
    assert outcome["status"] == "blocked"
    assert outcome["blocked_stage"] == "penyaluran"
    assert outcome["blocked_reason"] == "stale_authorization_epoch"
    assert outcome["policy_epoch"] == 2
    assert outcome["grant_issued_epoch"] == 1
    assert all(rec["model"] != "waqf.distribution" for rec in odoo.created_records)

    # Direct adapter stale policy_version enforcement check.
    stale_req = _make_sample_request(policy_version=1)
    stale_resp = adapter.evaluate(stale_req, expected_policy_version=2)
    assert stale_resp.decision == "deny"
    assert stale_resp.reason_code == "stale_policy_version"
    assert stale_resp.grant_status == "stale"


def test_scenario_d_http_transport_timeout_malformed_and_unsupported_protocol_fail_closed() -> None:
    server_mode = {"kind": "allow"}

    class _MockPepHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return

        def do_POST(self) -> None:  # noqa: N802
            length = int(self.headers.get("Content-Length", "0"))
            req_body = json.loads(self.rfile.read(length).decode("utf-8"))
            mode = server_mode["kind"]

            if mode == "timeout":
                time.sleep(0.4)
                return

            if mode == "malformed":
                raw = b"{not-valid-json"
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)
                return

            if mode == "missing_fields":
                raw = json.dumps({"protocol_version": "1", "decision": "allow"}).encode("utf-8")
            elif mode == "bad_version_resp":
                raw = json.dumps(
                    {
                        "protocol_version": "2",
                        "decision_id": "dec-v2",
                        "decision": "allow",
                        "reason_code": "ok",
                        "policy_version": req_body["policy_version"],
                        "grant_status": "valid",
                        "evaluated_at": "2026-12-11T05:32:00Z",
                    }
                ).encode("utf-8")
            else:
                raw = json.dumps(
                    {
                        "protocol_version": "1",
                        "decision_id": f"http-allow-{req_body['stage']}",
                        "decision": "allow",
                        "reason_code": "http_policy_allow",
                        "policy_version": req_body["policy_version"],
                        "grant_status": "valid",
                        "evaluated_at": "2026-12-11T05:32:00Z",
                    }
                ).encode("utf-8")

            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

    srv = ThreadingHTTPServer(("127.0.0.1", 0), _MockPepHandler)
    port = srv.server_address[1]
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()

    try:
        # 1. Valid HTTP allow across full B->C->A->D->E cluster stages
        http_adapter = NaeosPepAdapter(endpoint_url=f"http://127.0.0.1:{port}/pep", timeout_seconds=0.15)
        odoo_ok = MockOdooClient()
        orch = WaqfPipelineOrchestrator(
            llm_provider=MockLLMProvider(),
            odoo_client=odoo_ok,
            audit_chain=AuditChain(),
            policy_engine=RuntimePolicyEngine(external_pep_url=""),
            external_pep=http_adapter,
        )
        ok_res = orch.run_pipeline(WaqfPipelineOrchestrator.sample_payload(), workflow_run_id="run-http-ok")
        assert ok_res["status"] == "completed"
        assert len(odoo_ok.created_records) == 5

        # 2. Timeout -> fail closed with 0 Odoo mutations
        server_mode["kind"] = "timeout"
        resp_timeout = http_adapter.evaluate(_make_sample_request(), expected_policy_version=1)
        assert resp_timeout.decision == "deny"
        assert resp_timeout.reason_code == "pep_authority_unreachable_or_timeout"

        # 3. Malformed JSON -> fail closed
        server_mode["kind"] = "malformed"
        resp_bad_json = http_adapter.evaluate(_make_sample_request(), expected_policy_version=1)
        assert resp_bad_json.decision == "deny"

        # 4. Missing required response fields -> fail closed
        server_mode["kind"] = "missing_fields"
        resp_missing = http_adapter.evaluate(_make_sample_request(), expected_policy_version=1)
        assert resp_missing.decision == "deny"
        assert resp_missing.reason_code == "malformed_pep_response_fields"

        # 5. Unsupported response protocol_version -> fail closed
        server_mode["kind"] = "bad_version_resp"
        resp_v2 = http_adapter.evaluate(_make_sample_request(), expected_policy_version=1)
        assert resp_v2.decision == "deny"
        assert resp_v2.reason_code == "unsupported_response_protocol_version"

        # 6. Unsupported request protocol_version="2" -> fail closed before calling authority
        server_mode["kind"] = "allow"
        bad_req = _make_sample_request(protocol_version="2")
        with pytest.raises(PolicyEnforcementError) as exc_info:
            http_adapter.enforce_or_raise(bad_req, expected_policy_version=1)
        assert exc_info.value.decision.reason == "unsupported_protocol_version"
    finally:
        srv.shutdown()
        srv.server_close()
        t.join(timeout=2)

    # 7. Unreachable authority -> fail closed with 0 mock Odoo mutations
    dead_adapter = NaeosPepAdapter(endpoint_url=f"http://127.0.0.1:{port}/pep", timeout_seconds=0.1)
    dead_odoo = MockOdooClient()
    dead_orch = WaqfPipelineOrchestrator(
        llm_provider=MockLLMProvider(),
        odoo_client=dead_odoo,
        audit_chain=AuditChain(),
        policy_engine=RuntimePolicyEngine(external_pep_url=""),
        external_pep=dead_adapter,
    )
    dead_res = dead_orch.run_pipeline(WaqfPipelineOrchestrator.sample_payload())
    assert dead_res["status"] == "blocked"
    assert dead_res["blocked_stage"] == "penerimaan"
    assert dead_res["blocked_reason"] == "pep_authority_unreachable_or_timeout"
    assert dead_odoo.created_records == []


def test_scenario_e_toctou_race_check_audit_reconciliation_and_latency_stats() -> None:
    engine = RuntimePolicyEngine(external_pep_url="")
    grant = engine.issue_grant()
    odoo = MockOdooClient()

    def toctou_flip_during_external_check(req: NaeosPepRequest) -> Dict[str, Any]:
        # Simulate concurrent policy flip between initial check & final Odoo execution.
        engine.update_policy(block_odoo_mutations=True)
        return _allow_evaluator(req)

    toctou_adapter = NaeosPepAdapter(evaluator=toctou_flip_during_external_check)
    gated = _PolicyGatedOdooClient(
        inner=odoo,
        engine=engine,
        grant=grant,
        stage="penyaluran",
        external_pep=toctou_adapter,
        workflow_run_id="run-toctou",
        node_id="node-d",
    )

    with pytest.raises(PolicyEnforcementError) as exc_info:
        gated.create_record("waqf.distribution", {"amount": 5_000_000})
    assert exc_info.value.decision.decision == "stale_auth"
    assert exc_info.value.decision.reason == "stale_authorization_epoch_toctou"
    assert odoo.created_records == []

    # Repeated iterations for p50 / p95 latency instrumentation + full AuditChain reconciliation
    latencies: List[float] = []
    bench_adapter = NaeosPepAdapter(evaluator=_allow_evaluator)
    for idx in range(20):
        bench_engine = RuntimePolicyEngine(external_pep_url="")
        bench_audit = AuditChain()
        orch = WaqfPipelineOrchestrator(
            llm_provider=MockLLMProvider(),
            odoo_client=MockOdooClient(),
            audit_chain=bench_audit,
            policy_engine=bench_engine,
            external_pep=bench_adapter,
        )
        run_id = f"run-bench-{idx:02d}"
        res = orch.run_pipeline(WaqfPipelineOrchestrator.sample_payload(), workflow_run_id=run_id)
        assert res["status"] == "completed"
        run_decisions = [d for d in bench_adapter.decisions if d["workflow_run_id"] == run_id]
        latencies.extend(d["latency_ms"] for d in run_decisions)
        recon = reconcile_pep_with_audit_chain(run_decisions, bench_audit)
        assert recon["reconciled"] is True

    sorted_lat = sorted(latencies)
    p50 = sorted_lat[int(0.50 * (len(sorted_lat) - 1))]
    p95 = sorted_lat[math.ceil(0.95 * len(sorted_lat)) - 1]
    assert len(sorted_lat) == 100
    assert 0.0 <= p50 <= p95

    # Mismatched decision_id / missing stage triggers reconciled=False
    bad_recon = reconcile_pep_with_audit_chain(
        [
            NaeosPepResponse(
                protocol_version="1",
                decision_id="orphan-dec",
                decision="allow",
                reason_code="ok",
                policy_version=1,
                grant_status="valid",
                evaluated_at="2026-12-11T05:33:00Z",
            )
        ],
        AuditChain(),
    )
    assert bad_recon["reconciled"] is False
    assert bad_recon["unmatched_decision_count"] == 1


def test_digest_only_context_strips_secrets_and_pii_and_rejects_in_strict_mode() -> None:
    dirty_context = {
        "payload_digest": compute_payload_digest({"amount": 250_000}),
        "odoo_model": "waqf.pledge",
        "token": "leak-tok",
        "secret_key": "leak-sec",
        "password": "leak-pwd",
        "api_key": "leak-api",
        "authorization": "Bearer leak-auth",
        "raw_payload": {"wakif_email": "wakif@example.com"},
        "nested": {
            "nik": "3275010101900001",
            "email": "user@example.com",
            "phone": "+628123456789",
            "safe_flag": True,
        },
    }

    req = _make_sample_request(context=dirty_context)
    serialized = json.dumps(req.to_dict())
    for forbidden in ("leak-tok", "leak-sec", "leak-pwd", "leak-api", "leak-auth", "3275010101900001", "user@example.com", "+628123456789"):
        assert forbidden not in serialized

    assert req.context["odoo_model"] == "waqf.pledge"
    assert req.context["nested"] == {"safe_flag": True}
    assert len(req.redacted_fields) >= 8

    with pytest.raises(ValueError, match="Sensitive field forbidden"):
        sanitize_digest_only_context({"email": "a@b.com"}, reject_sensitive=True)

    # Missing payload_digest inside context must fail closed in NaeosPepAdapter
    no_digest_req = _make_sample_request(context={"odoo_model": "waqf.distribution"})
    resp = NaeosPepAdapter(evaluator=_allow_evaluator).evaluate(no_digest_req)
    assert resp.decision == "deny"
    assert resp.reason_code == "invalid_digest_only_context"
