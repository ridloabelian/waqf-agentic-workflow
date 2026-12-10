from __future__ import annotations

import pytest

from waqf_orchestrator.agents import create_agent
from waqf_orchestrator.pipeline import AuditChain, WaqfPipelineOrchestrator
from waqf_orchestrator.providers import MockLLMProvider, MockOdooClient


def test_individual_agents_produce_expected_odoo_models() -> None:
    sample = WaqfPipelineOrchestrator.sample_payload()
    odoo = MockOdooClient()
    llm = MockLLMProvider()

    expected_models = {
        "penerimaan": "waqf.pledge",
        "penjagaan": "waqf.asset.inspection",
        "pengembangan": "waqf.asset",
        "penyaluran": "waqf.distribution",
        "keuangan": "waqf.nazhir.share",
    }

    for role, model in expected_models.items():
        agent = create_agent(role, llm_provider=llm, odoo_client=odoo)
        res = agent.execute(sample)
        assert res.status == "completed"
        assert res.compliance.passed
        assert res.odoo_records[0]["model"] == model


def test_node_c_rejects_embeddings_in_lightweight_mode() -> None:
    agent = create_agent("penjagaan", llm_provider=MockLLMProvider(), odoo_client=MockOdooClient())
    with pytest.raises(ValueError, match="lightweight"):
        agent.execute({"asset_id": "A-01", "enable_embeddings": True})


def test_full_pipeline_execution_and_failover() -> None:
    orchestrator = WaqfPipelineOrchestrator(llm_provider=MockLLMProvider(), odoo_client=MockOdooClient())
    payload = WaqfPipelineOrchestrator.sample_payload()

    result = orchestrator.run_pipeline(payload, offline_nodes=["node-e", "node-c"])
    assert result["status"] == "completed"
    assert result["stages_executed"] == ["penerimaan", "penjagaan", "pengembangan", "penyaluran", "keuangan"]
    assert result["audit_verified"] is True
    assert result["audit_chain_length"] == 5

    failover_map = {ev["role"]: ev["failover_node"] for ev in result["failover_events"]}
    assert failover_map == {"penjagaan": "node-a", "keuangan": "node-d"}
    assert result["stage_results"]["keuangan"]["output"]["surplus_for_mauquf_alaih"] == 9_000_000.0
    assert len(result["stage_results"]["keuangan"]["output"]["statement_sha256"]) == 64


def test_pipeline_halts_on_sharia_violation() -> None:
    orchestrator = WaqfPipelineOrchestrator(llm_provider=MockLLMProvider(), odoo_client=MockOdooClient())
    bad_payload = WaqfPipelineOrchestrator.sample_payload()
    bad_payload["subsidy_from_infak"] = 0.0  # Unsubsidized MDR fee

    result = orchestrator.run_pipeline(bad_payload)
    assert result["status"] == "blocked"
    assert result["blocked_stage"] == "penerimaan"
    assert result["stages_executed"] == ["penerimaan"]
    assert result["audit_verified"] is True


def test_audit_chain_tamper_detection() -> None:
    chain = AuditChain()
    chain.append("penerimaan", "node-b", ["SS.003", "SS.004"], "completed", {"amount": 100})
    chain.append("keuangan", "node-e", ["SS.009", "SS.010"], "completed", {"net_yield": 10})
    assert chain.verify() is True

    # Simulate tampering on first entry
    chain.entries[0].status = "tampered"
    assert chain.verify() is False
