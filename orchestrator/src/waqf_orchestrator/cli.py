"""Command-line interface for WAQF LSP BWI multi-agent orchestration."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

from .agents import create_agent
from .anchor_export import export_governance_anchor_bundle, verify_governance_anchor_bundle
from .pipeline import AuditChain, WaqfPipelineOrchestrator
from .policy_pep import RuntimePolicyEngine
from .schemes import export_manifest_dict, get_scheme
from .server import serve_forever
from .sharia_guard import ShariaGuard
from .validator import validate_repository


def _load_json_input(input_file: Optional[str], use_sample: bool = False) -> Dict[str, Any]:
    if input_file:
        return json.loads(Path(input_file).read_text(encoding="utf-8"))
    if use_sample:
        return WaqfPipelineOrchestrator.sample_payload()
    if not sys.stdin.isatty():
        raw = sys.stdin.read().strip()
        if raw:
            return json.loads(raw)
    return WaqfPipelineOrchestrator.sample_payload()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="waqf-orchestrator",
        description="WAQF Distributed AI Agent Orchestrator (LSP BWI SS.001-SS.010).",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_serve = sub.add_parser("serve", help="Run the WAQF node agent HTTP/metrics server.")
    p_serve.add_argument("--host", default=os.environ.get("HOST", "0.0.0.0"))
    p_serve.add_argument("--port", type=int, default=int(os.environ.get("PORT", "8100")))

    p_pipe = sub.add_parser("run-pipeline", help="Execute end-to-end LSP BWI pipeline (B->C->A->D->E).")
    p_pipe.add_argument("--sample", action="store_true", help="Use built-in compliant sample payload.")
    p_pipe.add_argument("--input", help="Path to JSON payload file.")
    p_pipe.add_argument(
        "--offline",
        action="append",
        default=[],
        help="Simulate offline node(s) to verify failover routing (repeatable).",
    )
    p_pipe.add_argument("--provider", default="mock", choices=["mock", "auto"])
    p_pipe.add_argument(
        "--freeze-stage",
        action="append",
        default=[],
        help="Dynamically freeze stage(s) via NAEOS PEP before pipeline execution.",
    )
    p_pipe.add_argument(
        "--max-nazhir-ratio",
        type=float,
        default=None,
        help="Override maximum nazhir share ratio in NAEOS PEP (default 0.10).",
    )

    p_exp7 = sub.add_parser(
        "run-naeos-experiment",
        help="Execute the deterministic 7-day NAEOS mid-flight policy flip & stale-grant proof.",
    )
    p_exp7.add_argument("--flip-before-stage", default="penyaluran")
    p_exp7.add_argument("--input", help="Path to optional JSON payload file.")

    p_scheme = sub.add_parser("run-scheme", help="Execute agent mapped to a specific LSP BWI scheme.")
    p_scheme.add_argument("scheme_code", help="Scheme code (SS.001 through SS.010).")
    p_scheme.add_argument("--input", help="Path to JSON payload file.")
    p_scheme.add_argument("--provider", default="mock", choices=["mock", "auto"])

    p_comp = sub.add_parser("check-compliance", help="Run deterministic Sharia & PSAK 112/412 checks.")
    p_comp.add_argument("--stage", default="all")
    p_comp.add_argument("--input", help="Path to JSON payload file.")

    p_val = sub.add_parser("validate-configs", help="Validate compose files, mounts, YAML, and JSON configs.")
    p_val.add_argument("--repo-root", default=".", help="Path to repository root.")

    p_exp = sub.add_parser("export-lsp-bwi", help="Export LSP BWI scheme and node manifest JSON.")
    p_exp.add_argument("--out", help="Write manifest JSON to file path instead of stdout.")

    p_anc = sub.add_parser(
        "export-anchor-bundle",
        help="Export a waqf-governance-anchor-v1 cryptographic Merkle bundle.",
    )
    p_anc.add_argument(
        "--run-demo",
        action="store_true",
        help="Run the built-in compliant pipeline before exporting the governance anchor bundle.",
    )
    p_anc.add_argument("--input", help="Path to JSON payload file for pipeline run before export.")
    p_anc.add_argument("--node-id", default="node-a", help="Node identifier recorded in bundle.")
    p_anc.add_argument("--bundle-id", default=None, help="Optional explicit bundle_id override.")
    p_anc.add_argument("--output", "--out", dest="output", help="Write bundle JSON to file path instead of stdout.")

    p_ver = sub.add_parser(
        "verify-anchor-bundle",
        help="Verify a waqf-governance-anchor-v1 cryptographic Merkle bundle JSON file.",
    )
    p_ver.add_argument("--input", help="Path to exported bundle JSON file (reads stdin if omitted).")

    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "serve":
        serve_forever(host=args.host, port=args.port)
        return 0

    if args.command == "run-pipeline":
        os.environ["LLM_PROVIDER"] = args.provider
        payload = _load_json_input(args.input, use_sample=args.sample)
        engine = RuntimePolicyEngine()
        if args.freeze_stage or args.max_nazhir_ratio is not None:
            engine.update_policy(
                frozen_stages=args.freeze_stage or None,
                max_nazhir_share_ratio=args.max_nazhir_ratio,
            )
        orchestrator = WaqfPipelineOrchestrator(policy_engine=engine)
        result = orchestrator.run_pipeline(payload, offline_nodes=args.offline)
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0 if result["status"] == "completed" else 2

    if args.command == "run-naeos-experiment":
        payload = _load_json_input(args.input, use_sample=True)
        outcome = WaqfPipelineOrchestrator().run_7day_naeos_experiment(
            payload=payload,
            flip_before_stage=args.flip_before_stage,
        )
        print(json.dumps(outcome, indent=2, ensure_ascii=False))
        return 0 if outcome.get("audit_verified") and outcome.get("blocked_reason") == "stale_authorization_epoch" else 2

    if args.command == "run-scheme":
        os.environ["LLM_PROVIDER"] = args.provider
        scheme = get_scheme(args.scheme_code)
        payload = _load_json_input(args.input, use_sample=True)
        agent = create_agent(scheme.role)
        result = agent.execute(payload).to_dict()
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0 if result["status"] == "completed" else 2

    if args.command == "check-compliance":
        payload = _load_json_input(args.input, use_sample=True)
        res = ShariaGuard.evaluate_payload(args.stage, payload)
        print(json.dumps(res.to_dict(), indent=2, ensure_ascii=False))
        return 0 if res.passed else 2

    if args.command == "validate-configs":
        report = validate_repository(Path(args.repo_root).resolve())
        print(json.dumps(report.to_dict(), indent=2, ensure_ascii=False))
        return 0 if report.passed else 1

    if args.command == "export-lsp-bwi":
        manifest = export_manifest_dict()
        serialized = json.dumps(manifest, indent=2, ensure_ascii=False) + "\n"
        if args.out:
            out_path = Path(args.out)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(serialized, encoding="utf-8")
            print(f"Exported LSP BWI manifest to {out_path}")
        else:
            print(serialized)
        return 0

    if args.command == "export-anchor-bundle":
        audit_chain = AuditChain()
        policy_engine = RuntimePolicyEngine()
        orchestrator = WaqfPipelineOrchestrator(audit_chain=audit_chain, policy_engine=policy_engine)
        if args.run_demo or args.input or not args.output:
            payload = _load_json_input(args.input, use_sample=True)
            orchestrator.run_pipeline(payload)
        bundle = export_governance_anchor_bundle(
            audit_chain=audit_chain,
            policy_snapshot=policy_engine.current_snapshot(),
            node_id=args.node_id,
            bundle_id=args.bundle_id,
        )
        serialized = json.dumps(bundle, indent=2, ensure_ascii=False) + "\n"
        if args.output:
            out_path = Path(args.output)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(serialized, encoding="utf-8")
            print(f"Exported waqf-governance-anchor-v1 bundle to {out_path}")
        else:
            print(serialized, end="")
        return 0

    if args.command == "verify-anchor-bundle":
        bundle_data = _load_json_input(args.input, use_sample=False)
        res = verify_governance_anchor_bundle(bundle_data)
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0 if res.get("valid") else 2

    return 1
