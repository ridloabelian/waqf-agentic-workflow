"""Domain AI agents mapped to the 10 LSP BWI certification schemes."""

from __future__ import annotations

import hashlib
import json
import os
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml

from .providers import LLMProvider, MQTTAlertNormalizer, OdooClient, build_llm_provider, build_odoo_client
from .schemes import CLUSTER_NODES, ROLE_TO_NODE, get_schemes_for_role
from .sharia_guard import ComplianceResult, ShariaGuard


@dataclass
class AgentResult:
    """Standardized output artifact emitted by every WAQF domain agent."""

    run_id: str
    role: str
    node: str
    schemes: List[str]
    status: str
    compliance: ComplianceResult
    output: Dict[str, Any]
    odoo_records: List[Dict[str, Any]] = field(default_factory=list)
    evidence: Dict[str, Any] = field(default_factory=dict)
    timestamp_utc: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> Dict[str, Any]:
        data = asdict(self)
        data["compliance"] = self.compliance.to_dict()
        return data


class BaseWaqfAgent:
    """Shared execution lifecycle for Hermes-backed WAQF domain agents."""

    role: str = ""
    default_system_prompt: str = "Anda adalah agen AI WAQF sesuai standar LSP BWI."

    def __init__(
        self,
        llm_provider: Optional[LLMProvider] = None,
        odoo_client: Optional[OdooClient] = None,
        config_path: Optional[Path] = None,
    ) -> None:
        self.node_id = ROLE_TO_NODE[self.role]
        self.node_spec = CLUSTER_NODES[self.node_id]
        self.schemes = get_schemes_for_role(self.role)
        self.llm = llm_provider or build_llm_provider()
        self.odoo = odoo_client or build_odoo_client()
        self.config = self._load_config(config_path)

    def _load_config(self, config_path: Optional[Path]) -> Dict[str, Any]:
        candidates: List[Path] = []
        if config_path is not None:
            candidates.append(config_path)
        env_cfg = os.environ.get("HERMES_CONFIG_PATH")
        if env_cfg:
            candidates.append(Path(env_cfg))
        default_container_cfg = Path("/home/hermes/.hermes/config/agent.yml")
        if default_container_cfg.exists():
            candidates.append(default_container_cfg)

        for path in candidates:
            if path.is_file():
                loaded = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
                if isinstance(loaded, dict):
                    return loaded
        return {}

    @property
    def system_prompt(self) -> str:
        return str(self.config.get("system_prompt") or self.default_system_prompt)

    @property
    def model_name(self) -> Optional[str]:
        llm_cfg = self.config.get("llm")
        if isinstance(llm_cfg, dict) and llm_cfg.get("model"):
            return str(llm_cfg["model"])
        return None

    def _validate_node_constraints(self, payload: Dict[str, Any]) -> None:
        if self.node_spec.lightweight_only and bool(payload.get("enable_embeddings", False)):
            raise ValueError(
                f"Node {self.node_id} beroperasi dalam mode lightweight (RAM {self.node_spec.max_ram_gb}GB); "
                "embeddings dinonaktifkan."
            )

    def _execute_domain(
        self, payload: Dict[str, Any], compliance: ComplianceResult, target_node: str
    ) -> tuple[Dict[str, Any], List[Dict[str, Any]]]:
        raise NotImplementedError

    def execute(
        self,
        payload: Dict[str, Any],
        target_node: Optional[str] = None,
    ) -> AgentResult:
        """Run node constraint validation, ShariaGuard, domain logic, and LLM assessment."""
        self._validate_node_constraints(payload)
        active_node = target_node or self.node_id
        compliance = ShariaGuard.evaluate_payload(self.role, payload)
        scheme_codes = [scheme.code for scheme in self.schemes]

        if not compliance.passed:
            return AgentResult(
                run_id=str(uuid.uuid4()),
                role=self.role,
                node=active_node,
                schemes=scheme_codes,
                status="blocked",
                compliance=compliance,
                output={"reason": "Pelanggaran kepatuhan syariah/regulasi", "violations": compliance.violations},
                odoo_records=[],
                evidence={"schemes": scheme_codes, "blocked": True},
            )

        domain_output, odoo_records = self._execute_domain(payload, compliance, active_node)
        llm_response = self.llm.generate(
            role=self.role,
            system_prompt=self.system_prompt,
            user_payload={"payload": payload, "domain_output": domain_output},
            model=self.model_name,
        )
        domain_output["llm_assessment"] = {
            "provider": llm_response.provider,
            "model": llm_response.model,
            "node_used": llm_response.node_used,
            "latency_ms": llm_response.latency_ms,
            "content": llm_response.content,
        }

        evidence = {
            "schemes": scheme_codes,
            "expected_artifacts": [art for s in self.schemes for art in s.expected_evidence],
            "odoo_models": sorted({m for s in self.schemes for m in s.odoo_models}),
            "node_executed": active_node,
            "failovered": active_node != self.node_id,
        }
        return AgentResult(
            run_id=str(uuid.uuid4()),
            role=self.role,
            node=active_node,
            schemes=scheme_codes,
            status="completed",
            compliance=compliance,
            output=domain_output,
            odoo_records=odoo_records,
            evidence=evidence,
        )


class PenerimaanAgent(BaseWaqfAgent):
    """Node B Agent — SS.003 & SS.004 (Penerimaan Harta Benda Wakaf)."""

    role = "penerimaan"
    default_system_prompt = (
        "Agen Penerimaan Wakaf (SS.003 & SS.004). Verifikasi wakif, cegah unidentified deposit, "
        "pastikan AIW/APAIW lengkap dan pokok wakaf utuh 100% dari potongan MDR."
    )

    def _execute_domain(
        self, payload: Dict[str, Any], compliance: ComplianceResult, target_node: str
    ) -> tuple[Dict[str, Any], List[Dict[str, Any]]]:
        gross_amount = float(payload.get("gross_amount", 0.0))
        mdr_fee = float(payload.get("mdr_fee", 0.0))
        subsidy = float(payload.get("subsidy_from_infak", 0.0))
        net_principal = float(payload.get("net_recorded_principal", gross_amount - mdr_fee + subsidy))

        pledge_values = {
            "wakif_name": payload.get("wakif_name"),
            "pledge_type": payload.get("pledge_type", "aiw"),
            "waqf_type": payload.get("waqf_type", "uang"),
            "account_type": payload.get("account_type", "wakaf_abadi"),
            "gross_amount": gross_amount,
            "mdr_fee": mdr_fee,
            "subsidy_from_infak": subsidy,
            "net_recorded_principal": net_principal,
            "ppaiw_name": payload.get("ppaiw_name", ""),
            "witness_1_name": payload.get("witness_1_name", ""),
            "witness_2_name": payload.get("witness_2_name", ""),
            "ikrar_verified": bool(payload.get("ikrar_verified", True)),
        }
        record = self.odoo.create_record("waqf.pledge", pledge_values)
        return (
            {
                "wakif_verified": True,
                "principal_intact_100pct": net_principal >= gross_amount,
                "net_recorded_principal": net_principal,
                "pledge_type": pledge_values["pledge_type"],
            },
            [record],
        )


class PenjagaanAgent(BaseWaqfAgent):
    """Node C Agent — SS.005 & SS.006 (Penjagaan Harta Benda Wakaf, 8GB lightweight)."""

    role = "penjagaan"
    default_system_prompt = (
        "Agen Penjagaan Aset (SS.005 & SS.006) mode ringan tanpa embeddings. "
        "Pantau telemetri MQTT, kelayakan fisik/legal aset, dan eskalasi risiko."
    )

    def _execute_domain(
        self, payload: Dict[str, Any], compliance: ComplianceResult, target_node: str
    ) -> tuple[Dict[str, Any], List[Dict[str, Any]]]:
        topic = str(payload.get("mqtt_topic") or f"waqf/assets/{payload.get('asset_id', 'asset-01')}/telemetry")
        normalized = MQTTAlertNormalizer.normalize(topic, payload)
        inspection_values = {
            "asset_id": normalized["asset_id"],
            "severity": normalized["severity"],
            "requires_dispatch": normalized["requires_dispatch"],
            "inspection_status": payload.get("inspection_status", "verified"),
            "notes": normalized["notes"],
            "lightweight_mode": True,
        }
        record = self.odoo.create_record("waqf.asset.inspection", inspection_values)
        return (
            {
                "mode": "lightweight-text-only",
                "embeddings_enabled": False,
                "telemetry": normalized,
            },
            [record],
        )


class PengembanganAgent(BaseWaqfAgent):
    """Node A Agent — SS.001 & SS.002 (Pengelolaan & Pengembangan Harta Benda Wakaf)."""

    role = "pengembangan"
    default_system_prompt = (
        "Agen Pengelolaan & Pengembangan (SS.001 & SS.002). Evaluasi kelayakan investasi halal, "
        "proyeksi ROI, dan strategi optimalisasi aset wakaf produktif."
    )

    def _execute_domain(
        self, payload: Dict[str, Any], compliance: ComplianceResult, target_node: str
    ) -> tuple[Dict[str, Any], List[Dict[str, Any]]]:
        asset_value = float(payload.get("asset_value", payload.get("gross_amount", 0.0)))
        projected_yield_pct = float(payload.get("projected_yield_pct", 8.0))
        gross_yield = float(payload.get("gross_yield", round(asset_value * (projected_yield_pct / 100.0), 2)))
        direct_expenses = float(payload.get("direct_expenses", round(gross_yield * 0.15, 2)))
        net_yield = round(gross_yield - direct_expenses, 2)

        asset_values = {
            "asset_id": payload.get("asset_id", "WAQF-ASSET-001"),
            "proposal_type": payload.get("proposal_type", "produktif_syariah"),
            "asset_value": asset_value,
            "projected_yield_pct": projected_yield_pct,
            "gross_yield": gross_yield,
            "direct_expenses": direct_expenses,
            "net_yield": net_yield,
        }
        record = self.odoo.create_record("waqf.asset", asset_values)
        return (
            {
                "asset_id": asset_values["asset_id"],
                "gross_yield": gross_yield,
                "direct_expenses": direct_expenses,
                "net_yield": net_yield,
                "roi_pct": round((net_yield / asset_value) * 100.0, 2) if asset_value > 0 else 0.0,
            },
            [record],
        )


class PenyaluranAgent(BaseWaqfAgent):
    """Node D Agent — SS.007 & SS.008 (Penyaluran Manfaat & Hasil Pengembangan)."""

    role = "penyaluran"
    default_system_prompt = (
        "Agen Penyaluran Manfaat (SS.007 & SS.008). Lakukan screening mauquf 'alaih, "
        "penilaian SROI, dan alokasi penyaluran surplus sesuai ikrar wakif."
    )

    def _execute_domain(
        self, payload: Dict[str, Any], compliance: ComplianceResult, target_node: str
    ) -> tuple[Dict[str, Any], List[Dict[str, Any]]]:
        beneficiaries = list(payload.get("beneficiaries") or ["Penerima Manfaat Terverifikasi"])
        allocated_surplus = float(payload.get("allocated_surplus", payload.get("surplus_for_mauquf_alaih", 0.0)))
        disbursed_amount = float(payload.get("disbursed_amount", allocated_surplus))
        per_beneficiary = round(disbursed_amount / len(beneficiaries), 2) if beneficiaries else 0.0

        dist_values = {
            "program_name": payload.get("program_name", "Beasiswa & Pemberdayaan Mauquf 'Alaih"),
            "beneficiary_count": len(beneficiaries),
            "beneficiaries": beneficiaries,
            "disbursed_amount": disbursed_amount,
            "amount_per_beneficiary": per_beneficiary,
        }
        record = self.odoo.create_record("waqf.distribution", dist_values)
        return (
            {
                "program_name": dist_values["program_name"],
                "beneficiary_count": len(beneficiaries),
                "disbursed_amount": disbursed_amount,
                "amount_per_beneficiary": per_beneficiary,
            },
            [record],
        )


class KeuanganAgent(BaseWaqfAgent):
    """Node E Agent — SS.009 & SS.010 Level 9 (Keuangan & Pelaporan PSAK 112/412)."""

    role = "keuangan"
    default_system_prompt = (
        "Agen Keuangan & Pelaporan Level 9 (SS.009 & SS.010). Susun laporan PSAK 112/412, "
        "pastikan hak nazhir <= 10% hasil bersih (UU 41/2004 Pasal 12), dan hasilkan audit hash."
    )

    def _execute_domain(
        self, payload: Dict[str, Any], compliance: ComplianceResult, target_node: str
    ) -> tuple[Dict[str, Any], List[Dict[str, Any]]]:
        gross_yield = float(payload.get("gross_yield", 0.0))
        direct_expenses = float(payload.get("direct_expenses", 0.0))
        net_yield = float(payload.get("net_yield", round(gross_yield - direct_expenses, 2)))
        max_nazhir = round(max(net_yield, 0.0) * 0.10, 2)
        actual_nazhir = float(payload.get("nazhir_share_amount", max_nazhir))
        surplus_mauquf_alaih = round(max(net_yield, 0.0) - actual_nazhir, 2)

        psak_summary = {
            "period": payload.get("period", datetime.now(timezone.utc).strftime("%Y-%m")),
            "waqf_account_code": payload.get("waqf_account_code", "3101-WAKAF-ABADI"),
            "infak_account_code": payload.get("infak_account_code", "4101-INFAK-OPS"),
            "gross_yield": gross_yield,
            "direct_expenses": direct_expenses,
            "net_yield": net_yield,
            "max_allowed_nazhir_share": max_nazhir,
            "actual_nazhir_share": actual_nazhir,
            "surplus_for_mauquf_alaih": surplus_mauquf_alaih,
        }
        canonical = json.dumps(psak_summary, sort_keys=True, ensure_ascii=False)
        psak_summary["statement_sha256"] = hashlib.sha256(canonical.encode("utf-8")).hexdigest()

        share_record = self.odoo.create_record("waqf.nazhir.share", psak_summary)
        return psak_summary, [share_record]


AGENT_CLASSES: Dict[str, type[BaseWaqfAgent]] = {
    "penerimaan": PenerimaanAgent,
    "penjagaan": PenjagaanAgent,
    "pengembangan": PengembanganAgent,
    "penyaluran": PenyaluranAgent,
    "keuangan": KeuanganAgent,
}


def create_agent(
    role: str,
    llm_provider: Optional[LLMProvider] = None,
    odoo_client: Optional[OdooClient] = None,
    config_path: Optional[Path] = None,
) -> BaseWaqfAgent:
    """Instantiate a WAQF domain agent by role name."""
    normalized = role.strip().lower()
    if normalized not in AGENT_CLASSES:
        raise KeyError(f"Unknown agent role '{role}'. Expected one of {sorted(AGENT_CLASSES)}")
    return AGENT_CLASSES[normalized](
        llm_provider=llm_provider,
        odoo_client=odoo_client,
        config_path=config_path,
    )
