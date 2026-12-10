"""Lightweight HTTP API and Prometheus metrics server for WAQF node agents."""

from __future__ import annotations

import json
import os
import time
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Dict, Optional, Tuple
from urllib.parse import urlparse

from .agents import AGENT_CLASSES, create_agent
from .anchor_export import export_governance_anchor_bundle, verify_governance_anchor_bundle
from .naeos_pep import NaeosPepAdapter
from .pipeline import AuditChain, WaqfPipelineOrchestrator
from .policy_pep import RuntimePolicyEngine
from .providers import LLMProvider, OdooClient, build_llm_provider, build_odoo_client
from .schemes import CLUSTER_NODES, export_manifest_dict
from .sharia_guard import ShariaGuard


class ServerState:
    """Mutable metrics and orchestrator state shared across HTTP handler threads."""

    def __init__(
        self,
        node_id: str,
        role: str,
        llm_provider: Optional[LLMProvider] = None,
        odoo_client: Optional[OdooClient] = None,
        policy_engine: Optional[RuntimePolicyEngine] = None,
        external_pep: Optional[NaeosPepAdapter] = None,
    ) -> None:
        self.node_id = node_id
        self.role = role
        self.started_at = time.time()
        self.requests_total = 0
        self.compliance_violations_total = 0
        self.pipeline_runs_total = 0
        self.policy_denials_total = 0
        self.llm = llm_provider or build_llm_provider()
        self.odoo = odoo_client or build_odoo_client()
        self.audit = AuditChain()
        self.policy_engine = policy_engine or RuntimePolicyEngine()
        self.external_pep = external_pep
        self.orchestrator = WaqfPipelineOrchestrator(
            llm_provider=self.llm,
            odoo_client=self.odoo,
            audit_chain=self.audit,
            policy_engine=self.policy_engine,
            external_pep=self.external_pep,
        )


def _make_handler(state: ServerState) -> type[BaseHTTPRequestHandler]:
    class WaqfRequestHandler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return

        def _send_json(self, status: int, body: Dict[str, Any]) -> None:
            raw = json.dumps(body, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def _send_text(self, status: int, body: str, content_type: str = "text/plain; charset=utf-8") -> None:
            raw = body.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def _read_json_body(self) -> Dict[str, Any]:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0:
                return {}
            raw = self.rfile.read(length)
            parsed = json.loads(raw.decode("utf-8"))
            if not isinstance(parsed, dict):
                raise ValueError("JSON request body must be an object.")
            return parsed

        def do_GET(self) -> None:  # noqa: N802
            state.requests_total += 1
            path = urlparse(self.path).path

            if path == "/health":
                node_spec = CLUSTER_NODES.get(state.node_id)
                self._send_json(
                    HTTPStatus.OK,
                    {
                        "status": "ok",
                        "node": state.node_id,
                        "role": state.role,
                        "schemes": list(node_spec.schemes) if node_spec else [],
                        "mode": os.environ.get("HERMES_MODE", "standard"),
                        "uptime_seconds": round(time.time() - state.started_at, 2),
                    },
                )
                return

            if path == "/metrics":
                lines = [
                    "# HELP waqf_agent_up Whether the WAQF agent HTTP server is healthy.",
                    "# TYPE waqf_agent_up gauge",
                    f'waqf_agent_up{{node="{state.node_id}",role="{state.role}"}} 1',
                    "# HELP waqf_agent_requests_total Total HTTP requests handled.",
                    "# TYPE waqf_agent_requests_total counter",
                    f'waqf_agent_requests_total{{node="{state.node_id}",role="{state.role}"}} {state.requests_total}',
                    "# HELP waqf_compliance_violations_total Total Sharia compliance violations detected.",
                    "# TYPE waqf_compliance_violations_total counter",
                    f'waqf_compliance_violations_total{{node="{state.node_id}"}} {state.compliance_violations_total}',
                    "# HELP waqf_pipeline_runs_total Total end-to-end LSP BWI pipeline runs.",
                    "# TYPE waqf_pipeline_runs_total counter",
                    f'waqf_pipeline_runs_total{{node="{state.node_id}"}} {state.pipeline_runs_total}',
                    "# HELP waqf_policy_epoch Current NAEOS runtime governance policy epoch.",
                    "# TYPE waqf_policy_epoch gauge",
                    f'waqf_policy_epoch{{node="{state.node_id}"}} {state.policy_engine.current_snapshot().policy_epoch}',
                    "# HELP waqf_policy_denials_total Total runtime PEP policy denials or stale-grant rejections.",
                    "# TYPE waqf_policy_denials_total counter",
                    f'waqf_policy_denials_total{{node="{state.node_id}"}} {state.policy_denials_total}',
                ]
                self._send_text(HTTPStatus.OK, "\n".join(lines) + "\n", "text/plain; version=0.0.4; charset=utf-8")
                return

            if path == "/api/v1/policy":
                self._send_json(HTTPStatus.OK, state.policy_engine.current_snapshot().to_dict())
                return

            if path == "/api/v1/schemes":
                manifest = export_manifest_dict()
                self._send_json(HTTPStatus.OK, {"scheme_count": manifest["scheme_count"], "schemes": manifest["schemes"]})
                return

            if path == "/api/v1/nodes":
                manifest = export_manifest_dict()
                self._send_json(HTTPStatus.OK, {"nodes": manifest["nodes"], "failover_map": manifest["failover_map"]})
                return

            if path == "/api/v1/audit/anchor-bundle":
                bundle = export_governance_anchor_bundle(
                    audit_chain=state.audit,
                    policy_snapshot=state.policy_engine.current_snapshot(),
                    node_id=state.node_id,
                )
                self._send_json(HTTPStatus.OK, bundle)
                return

            if path == "/api/v1/audit":
                self._send_json(
                    HTTPStatus.OK,
                    {
                        "verified": state.audit.verify(),
                        "count": len(state.audit.entries),
                        "entries": state.audit.to_list(),
                    },
                )
                return

            self._send_json(HTTPStatus.NOT_FOUND, {"error": f"Unknown endpoint: {path}"})

        def do_POST(self) -> None:  # noqa: N802
            state.requests_total += 1
            path = urlparse(self.path).path

            try:
                body = self._read_json_body()
            except Exception as exc:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": f"Invalid JSON payload: {exc}"})
                return

            if path == "/api/v1/compliance/check":
                stage = str(body.get("stage", "all"))
                payload = body.get("payload") if isinstance(body.get("payload"), dict) else body
                result = ShariaGuard.evaluate_payload(stage, payload)
                if not result.passed:
                    state.compliance_violations_total += len(result.violations)
                self._send_json(HTTPStatus.OK, result.to_dict())
                return

            if path.startswith("/api/v1/agents/") and path.endswith("/execute"):
                role = path[len("/api/v1/agents/") : -len("/execute")].strip("/")
                if role not in AGENT_CLASSES:
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": f"Unknown agent role: {role}"})
                    return
                try:
                    agent = create_agent(role, llm_provider=state.llm, odoo_client=state.odoo)
                    res = agent.execute(body)
                    if not res.compliance.passed:
                        state.compliance_violations_total += len(res.compliance.violations)
                    self._send_json(HTTPStatus.OK, res.to_dict())
                except ValueError as exc:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
                return

            if path == "/api/v1/audit/verify-bundle":
                bundle_obj = (
                    body["bundle"]
                    if isinstance(body.get("bundle"), dict) and "contract" not in body
                    else body
                )
                verification = verify_governance_anchor_bundle(bundle_obj)
                self._send_json(HTTPStatus.OK, verification)
                return

            if path == "/api/v1/policy/update":
                frozen_stages = body.get("frozen_stages")
                if frozen_stages is not None and not isinstance(frozen_stages, (list, tuple)):
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": "frozen_stages must be a JSON array of stage names."})
                    return
                try:
                    snap = state.policy_engine.update_policy(
                        frozen_stages=frozen_stages,
                        max_nazhir_share_ratio=body.get("max_nazhir_share_ratio"),
                        require_full_mdr_subsidy=body.get("require_full_mdr_subsidy"),
                        block_odoo_mutations=body.get("block_odoo_mutations"),
                    )
                except (TypeError, ValueError) as exc:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
                    return
                self._send_json(HTTPStatus.OK, {"updated": True, "policy": snap.to_dict()})
                return

            if path == "/api/v1/pipeline/experiment-7day":
                state.pipeline_runs_total += 1
                exp_payload = body.get("payload") if isinstance(body.get("payload"), dict) else None
                flip_before = str(body.get("flip_before_stage") or "penyaluran")
                frozen_stages = body.get("frozen_stages")
                if frozen_stages is not None and not isinstance(frozen_stages, (list, tuple)):
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": "frozen_stages must be a JSON array of stage names."})
                    return
                try:
                    outcome = state.orchestrator.run_7day_naeos_experiment(
                        payload=exp_payload,
                        flip_before_stage=flip_before,
                        frozen_stages=frozen_stages,
                        max_nazhir_share_ratio=body.get("max_nazhir_share_ratio"),
                        block_odoo_mutations=body.get("block_odoo_mutations"),
                    )
                except (TypeError, ValueError) as exc:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
                    return
                if outcome.get("status") != "completed":
                    state.policy_denials_total += 1
                self._send_json(HTTPStatus.OK, outcome)
                return

            if path == "/api/v1/pipeline/run":
                state.pipeline_runs_total += 1
                offline_nodes = body.pop("offline_nodes", None)
                payload = body.get("payload") if isinstance(body.get("payload"), dict) else body
                if not payload:
                    payload = WaqfPipelineOrchestrator.sample_payload()
                outcome = state.orchestrator.run_pipeline(payload, offline_nodes=offline_nodes)
                if outcome["status"] != "completed":
                    state.compliance_violations_total += 1
                    if outcome.get("blocked_decision") in {"deny", "stale_auth"}:
                        state.policy_denials_total += 1
                self._send_json(HTTPStatus.OK, outcome)
                return

            self._send_json(HTTPStatus.NOT_FOUND, {"error": f"Unknown endpoint: {path}"})

    return WaqfRequestHandler


def create_http_server(
    host: str = "0.0.0.0",
    port: int = 8100,
    node_id: Optional[str] = None,
    role: Optional[str] = None,
    llm_provider: Optional[LLMProvider] = None,
    odoo_client: Optional[OdooClient] = None,
    policy_engine: Optional[RuntimePolicyEngine] = None,
    external_pep: Optional[NaeosPepAdapter] = None,
) -> Tuple[ThreadingHTTPServer, ServerState]:
    """Instantiate the WAQF agent HTTP server without blocking."""
    resolved_node = node_id or os.environ.get("HERMES_NODE", "node-a")
    resolved_role = role or os.environ.get("HERMES_ROLE", "pengembangan")
    state = ServerState(
        node_id=resolved_node,
        role=resolved_role,
        llm_provider=llm_provider,
        odoo_client=odoo_client,
        policy_engine=policy_engine,
        external_pep=external_pep,
    )
    server = ThreadingHTTPServer((host, port), _make_handler(state))
    return server, state


def serve_forever(host: str = "0.0.0.0", port: int = 8100) -> None:
    """Start the WAQF HTTP server and serve until KeyboardInterrupt."""
    server, _ = create_http_server(host=host, port=port)
    try:
        server.serve_forever()
    finally:
        server.server_close()
