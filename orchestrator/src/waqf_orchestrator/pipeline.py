"""End-to-end LSP BWI workflow pipeline and SHA-256 tamper-evident audit chain."""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

from .agents import AgentResult, create_agent
from .providers import LLMProvider, OdooClient, build_llm_provider, build_odoo_client
from .schemes import ROLE_TO_NODE, resolve_target_node


@dataclass
class AuditEntry:
    """Single immutable-linked entry in the WAQF orchestration audit log."""

    index: int
    timestamp_utc: str
    stage: str
    node: str
    schemes: List[str]
    status: str
    payload_hash: str
    prev_hash: str
    record_hash: str


class AuditChain:
    """Appends and cryptographically verifies SHA-256 linked stage entries."""

    GENESIS_HASH = "0" * 64

    def __init__(self, log_path: Optional[Path] = None) -> None:
        self.entries: List[AuditEntry] = []
        self.log_path = log_path

    @staticmethod
    def _hash_data(data: Any) -> str:
        serialized = json.dumps(data, sort_keys=True, ensure_ascii=False, default=str)
        return hashlib.sha256(serialized.encode("utf-8")).hexdigest()

    def append(self, stage: str, node: str, schemes: List[str], status: str, payload: Dict[str, Any]) -> AuditEntry:
        """Append a new stage record chained to the previous entry hash."""
        prev_hash = self.entries[-1].record_hash if self.entries else self.GENESIS_HASH
        idx = len(self.entries)
        ts = datetime.now(timezone.utc).isoformat()
        payload_hash = self._hash_data(payload)
        body = {
            "index": idx,
            "timestamp_utc": ts,
            "stage": stage,
            "node": node,
            "schemes": schemes,
            "status": status,
            "payload_hash": payload_hash,
            "prev_hash": prev_hash,
        }
        record_hash = self._hash_data(body)
        entry = AuditEntry(**body, record_hash=record_hash)
        self.entries.append(entry)

        if self.log_path is not None:
            self.log_path.parent.mkdir(parents=True, exist_ok=True)
            with self.log_path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(asdict(entry), ensure_ascii=False) + "\n")
        return entry

    def verify(self) -> bool:
        """Recompute hashes across the entire chain and confirm integrity."""
        expected_prev = self.GENESIS_HASH
        for idx, entry in enumerate(self.entries):
            if entry.index != idx or entry.prev_hash != expected_prev:
                return False
            body = {
                "index": entry.index,
                "timestamp_utc": entry.timestamp_utc,
                "stage": entry.stage,
                "node": entry.node,
                "schemes": entry.schemes,
                "status": entry.status,
                "payload_hash": entry.payload_hash,
                "prev_hash": entry.prev_hash,
            }
            if self._hash_data(body) != entry.record_hash:
                return False
            expected_prev = entry.record_hash
        return True

    def to_list(self) -> List[Dict[str, Any]]:
        return [asdict(e) for e in self.entries]


class WaqfPipelineOrchestrator:
    """Executes the canonical LSP BWI workflow: B -> C -> A -> D -> E."""

    CANONICAL_STAGE_ORDER = ("penerimaan", "penjagaan", "pengembangan", "penyaluran", "keuangan")

    def __init__(
        self,
        llm_provider: Optional[LLMProvider] = None,
        odoo_client: Optional[OdooClient] = None,
        audit_chain: Optional[AuditChain] = None,
    ) -> None:
        self.llm = llm_provider or build_llm_provider()
        self.odoo = odoo_client or build_odoo_client()
        self.audit = audit_chain or AuditChain()

    @staticmethod
    def sample_payload() -> Dict[str, Any]:
        """Return a valid end-to-end sample Waqf payload covering SS.001-SS.010."""
        return {
            "wakif_name": "H. Ahmad Fauzi",
            "ikrar_verified": True,
            "ikrar_text": "Saya mewakafkan dana produktif untuk pemberdayaan ekonomi umat.",
            "pledge_type": "aiw",
            "waqf_type": "uang",
            "account_type": "wakaf_abadi",
            "gross_amount": 100_000_000.0,
            "mdr_fee": 150_000.0,
            "subsidy_from_infak": 150_000.0,
            "net_recorded_principal": 100_000_000.0,
            "asset_id": "WAQF-PROD-2026-001",
            "asset_category": "uang_produktif",
            "risk_level": "low",
            "inspection_status": "verified",
            "proposal_type": "pembiayaan_umkm_syariah",
            "asset_value": 100_000_000.0,
            "projected_yield_pct": 12.0,
            "gross_yield": 12_000_000.0,
            "direct_expenses": 2_000_000.0,
            "nazhir_share_amount": 1_000_000.0,
            "program_name": "Beasiswa Tahfidz & Modal Usaha Mikro",
            "beneficiaries": ["Penerima A", "Penerima B", "Penerima C"],
            "waqf_account_code": "3101-WAKAF-ABADI",
            "infak_account_code": "4101-INFAK-OPS",
            "period": "2026-12",
        }

    def run_pipeline(
        self,
        payload: Dict[str, Any],
        offline_nodes: Optional[Iterable[str]] = None,
    ) -> Dict[str, Any]:
        """Run all 5 LSP BWI stages in canonical order with compliance gating & failover."""
        working_payload = dict(payload)
        stage_results: Dict[str, Dict[str, Any]] = {}
        failover_events: List[Dict[str, str]] = []
        blocked_stage: Optional[str] = None

        for role in self.CANONICAL_STAGE_ORDER:
            primary_node = ROLE_TO_NODE[role]
            target_node, failovered, impact = resolve_target_node(primary_node, offline_nodes)
            if failovered:
                failover_events.append(
                    {
                        "role": role,
                        "primary_node": primary_node,
                        "failover_node": target_node,
                        "impact": impact or "",
                    }
                )

            agent = create_agent(role=role, llm_provider=self.llm, odoo_client=self.odoo)
            result: AgentResult = agent.execute(working_payload, target_node=target_node)
            result_dict = result.to_dict()
            stage_results[role] = result_dict

            self.audit.append(
                stage=role,
                node=target_node,
                schemes=result.schemes,
                status=result.status,
                payload=result_dict,
            )

            if result.status != "completed":
                blocked_stage = role
                break

            # Propagate derived financial values forward (e.g. net_yield -> surplus -> distribution)
            if role == "pengembangan":
                net_yield = float(result.output.get("net_yield", 0.0))
                working_payload.setdefault("net_yield", net_yield)
                if "nazhir_share_amount" not in working_payload:
                    working_payload["nazhir_share_amount"] = round(max(net_yield, 0.0) * 0.10, 2)
                working_payload.setdefault(
                    "allocated_surplus",
                    round(max(net_yield, 0.0) - float(working_payload["nazhir_share_amount"]), 2),
                )

        overall_status = "completed" if blocked_stage is None else "blocked"
        return {
            "status": overall_status,
            "blocked_stage": blocked_stage,
            "stages_executed": list(stage_results.keys()),
            "stage_results": stage_results,
            "failover_events": failover_events,
            "audit_verified": self.audit.verify(),
            "audit_chain_length": len(self.audit.entries),
            "audit_head_hash": self.audit.entries[-1].record_hash if self.audit.entries else None,
        }
