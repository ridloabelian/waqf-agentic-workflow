from __future__ import annotations

import json
import threading
import urllib.request
from pathlib import Path
from typing import Any, Dict

from waqf_orchestrator.cli import main as cli_main
from waqf_orchestrator.pipeline import WaqfPipelineOrchestrator
from waqf_orchestrator.providers import MockLLMProvider, MockOdooClient
from waqf_orchestrator.server import create_http_server


def _http_json(url: str, payload: Dict[str, Any] | None = None) -> Dict[str, Any]:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {"Content-Type": "application/json"} if payload is not None else {}
    req = urllib.request.Request(url, data=data, headers=headers, method="POST" if data is not None else "GET")
    with urllib.request.urlopen(req, timeout=5) as resp:
        return json.loads(resp.read().decode("utf-8"))


def test_http_server_endpoints() -> None:
    server, _ = create_http_server(
        host="127.0.0.1",
        port=0,
        node_id="node-a",
        role="pengembangan",
        llm_provider=MockLLMProvider(),
        odoo_client=MockOdooClient(),
    )
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{port}"

    try:
        health = _http_json(f"{base}/health")
        assert health["status"] == "ok"
        assert health["node"] == "node-a"
        assert health["schemes"] == ["SS.001", "SS.002"]

        schemes = _http_json(f"{base}/api/v1/schemes")
        assert schemes["scheme_count"] == 10

        nodes = _http_json(f"{base}/api/v1/nodes")
        assert "node-e" in nodes["nodes"]

        comp = _http_json(
            f"{base}/api/v1/compliance/check",
            {"stage": "keuangan", "payload": {"net_yield": 1000, "nazhir_share_amount": 200}},
        )
        assert comp["passed"] is False

        agent_res = _http_json(f"{base}/api/v1/agents/penerimaan/execute", WaqfPipelineOrchestrator.sample_payload())
        assert agent_res["status"] == "completed"

        pipe_res = _http_json(f"{base}/api/v1/pipeline/run", WaqfPipelineOrchestrator.sample_payload())
        assert pipe_res["status"] == "completed"
        assert pipe_res["audit_verified"] is True

        audit = _http_json(f"{base}/api/v1/audit")
        assert audit["verified"] is True
        assert audit["count"] == 5

        with urllib.request.urlopen(f"{base}/metrics", timeout=5) as resp:
            metrics_text = resp.read().decode("utf-8")
        assert "waqf_agent_up" in metrics_text
        assert "waqf_pipeline_runs_total" in metrics_text
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def test_cli_subcommands(tmp_path: Path, capsys: Any) -> None:
    repo_root = Path(__file__).resolve().parents[1]
    assert cli_main(["validate-configs", "--repo-root", str(repo_root)]) == 0
    val_out = json.loads(capsys.readouterr().out)
    assert val_out["passed"] is True

    assert cli_main(["run-pipeline", "--sample"]) == 0
    pipe_out = json.loads(capsys.readouterr().out)
    assert pipe_out["status"] == "completed"

    assert cli_main(["run-scheme", "SS.009"]) == 0
    scheme_out = json.loads(capsys.readouterr().out)
    assert scheme_out["node"] == "node-e"

    out_manifest = tmp_path / "manifest.json"
    assert cli_main(["export-lsp-bwi", "--out", str(out_manifest)]) == 0
    capsys.readouterr()
    assert json.loads(out_manifest.read_text(encoding="utf-8"))["scheme_count"] == 10
