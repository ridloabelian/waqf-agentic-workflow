"""Registry of 10 LSP BWI certification schemes, cluster nodes, and failover routing."""

from __future__ import annotations

import os
from dataclasses import asdict, dataclass, field
from typing import Dict, Iterable, List, Optional, Tuple


@dataclass(frozen=True)
class LspBwiScheme:
    """Metadata and operational mapping for one LSP BWI certification scheme."""

    code: str
    title: str
    scheme_type: str
    level: Optional[int]
    node: str
    role: str
    domain: str
    competencies: Tuple[str, ...]
    required_inputs: Tuple[str, ...]
    expected_evidence: Tuple[str, ...]
    odoo_models: Tuple[str, ...]


@dataclass(frozen=True)
class ClusterNode:
    """Cluster node specification synced with active Tailscale mesh."""

    node_id: str
    label: str
    hardware: str
    default_host: str
    env_var: str
    role: str
    schemes: Tuple[str, ...]
    agent_port: Optional[int]
    max_ram_gb: int
    lightweight_only: bool = False
    supports_ollama: bool = False
    services: Tuple[str, ...] = field(default_factory=tuple)

    @property
    def host(self) -> str:
        """Resolve host IP or MagicDNS name from environment with default fallback."""
        return os.environ.get(self.env_var, self.default_host)


@dataclass(frozen=True)
class FailoverRule:
    """Defines primary-to-fallback failover target and operational impact."""

    primary_node: str
    fallback_node: str
    secondary_fallback: Optional[str]
    impact: str


LSP_BWI_SCHEMES: Dict[str, LspBwiScheme] = {
    "SS.001": LspBwiScheme(
        code="SS.001",
        title="Perencanaan Pengelolaan & Pengembangan Harta Benda Wakaf",
        scheme_type="Okupasi",
        level=0,
        node="node-a",
        role="pengembangan",
        domain="Pengembangan",
        competencies=(
            "Analisis kelayakan investasi syariah",
            "Perencanaan pengembangan aset wakaf produktif",
            "Optimasi portofolio investasi wakaf",
            "Penilaian risiko pengembangan aset",
        ),
        required_inputs=("asset_id", "asset_value", "proposal_type", "projected_yield_pct"),
        expected_evidence=("investment_feasibility_memo", "portfolio_allocation_plan"),
        odoo_models=("waqf.asset",),
    ),
    "SS.002": LspBwiScheme(
        code="SS.002",
        title="Pelaksanaan Pengelolaan & Pengembangan Harta Benda Wakaf",
        scheme_type="Klaster",
        level=0,
        node="node-a",
        role="pengembangan",
        domain="Pengembangan",
        competencies=(
            "Monitoring real-time aset wakaf produktif",
            "Penjadwalan pemeliharaan aset",
            "Pelacakan imbal hasil (ROI) pengembangan",
            "Pelaporan kinerja operasional aset",
        ),
        required_inputs=("asset_id", "gross_yield", "direct_expenses"),
        expected_evidence=("asset_performance_log", "maintenance_schedule"),
        odoo_models=("waqf.asset",),
    ),
    "SS.003": LspBwiScheme(
        code="SS.003",
        title="Perencanaan Penerimaan Harta Benda Wakaf",
        scheme_type="Okupasi",
        level=0,
        node="node-b",
        role="penerimaan",
        domain="Penerimaan",
        competencies=(
            "Screening calon wakif dan kepatuhan KYC/AML",
            "Due diligence kelayakan & kehalalan harta benda wakaf",
            "Perencanaan proses penerimaan & akad ikrar wakaf",
            "Verifikasi kepatuhan hukum UU No. 41/2004",
        ),
        required_inputs=("wakif_name", "waqf_type", "gross_amount", "account_type"),
        expected_evidence=("wakif_screening_report", "due_diligence_checklist"),
        odoo_models=("waqf.pledge", "waqf.type"),
    ),
    "SS.004": LspBwiScheme(
        code="SS.004",
        title="Pelaksanaan Penerimaan Harta Benda Wakaf",
        scheme_type="Okupasi",
        level=0,
        node="node-b",
        role="penerimaan",
        domain="Penerimaan",
        competencies=(
            "Verifikasi fisik dan legalitas harta wakaf",
            "Validasi AIW/APAIW oleh PPAIW dan 2 saksi",
            "Registrasi transaksi wakaf ke database ERP",
            "Penjaminan keutuhan pokok wakaf 100% dari potongan MDR",
        ),
        required_inputs=("ikrar_verified", "pledge_type", "gross_amount", "net_recorded_principal"),
        expected_evidence=("aiw_verification_record", "odoo_pledge_registration"),
        odoo_models=("waqf.pledge", "waqf.type"),
    ),
    "SS.005": LspBwiScheme(
        code="SS.005",
        title="Perencanaan Penjagaan Harta Benda Wakaf",
        scheme_type="Klaster",
        level=None,
        node="node-c",
        role="penjagaan",
        domain="Penjagaan",
        competencies=(
            "Perencanaan sistem keamanan fisik & digital aset wakaf",
            "Penilaian risiko kerusakan, sengketa, dan kehilangan aset",
            "Perencanaan asuransi syariah (takaful) aset wakaf",
            "Perencanaan jadwal audit kepatuhan berkala",
        ),
        required_inputs=("asset_id", "asset_category", "risk_level"),
        expected_evidence=("security_risk_plan", "inspection_schedule"),
        odoo_models=("waqf.asset", "waqf.asset.inspection"),
    ),
    "SS.006": LspBwiScheme(
        code="SS.006",
        title="Pelaksanaan Penjagaan Harta Benda Wakaf",
        scheme_type="Okupasi",
        level=0,
        node="node-c",
        role="penjagaan",
        domain="Penjagaan",
        competencies=(
            "Monitoring telemetri keamanan & IoT MQTT secara real-time",
            "Eksekusi pemeliharaan rutin aset wakaf",
            "Pelaksanaan audit kepatuhan fisik & legal",
            "Respons insiden keamanan atau kerusakan aset",
        ),
        required_inputs=("asset_id", "inspection_status"),
        expected_evidence=("iot_telemetry_digest", "inspection_audit_record"),
        odoo_models=("waqf.asset", "waqf.asset.inspection"),
    ),
    "SS.007": LspBwiScheme(
        code="SS.007",
        title="Perencanaan Penyaluran Manfaat & Hasil Pengembangan",
        scheme_type="Klaster",
        level=None,
        node="node-d",
        role="penyaluran",
        domain="Penyaluran",
        competencies=(
            "Perencanaan program penyaluran manfaat sesuai ikrar wakif",
            "Screening dan verifikasi kelayakan mauquf 'alaih",
            "Penilaian proyeksi dampak sosial (SROI)",
            "Penyusunan strategi distribusi manfaat",
        ),
        required_inputs=("program_name", "beneficiaries", "allocated_surplus"),
        expected_evidence=("distribution_strategy_plan", "beneficiary_eligibility_matrix"),
        odoo_models=("waqf.distribution.program", "waqf.beneficiary"),
    ),
    "SS.008": LspBwiScheme(
        code="SS.008",
        title="Pelaksanaan Penyaluran Manfaat & Hasil Pengembangan",
        scheme_type="Okupasi",
        level=0,
        node="node-d",
        role="penyaluran",
        domain="Penyaluran",
        competencies=(
            "Eksekusi penyaluran manfaat kepada mauquf 'alaih",
            "Monitoring realisasi penerimaan manfaat",
            "Pengumpulan umpan balik & bukti serah terima",
            "Pelaporan realisasi penyaluran manfaat",
        ),
        required_inputs=("program_name", "disbursed_amount", "beneficiary_count"),
        expected_evidence=("disbursement_receipt_log", "impact_feedback_summary"),
        odoo_models=("waqf.distribution", "waqf.beneficiary"),
    ),
    "SS.009": LspBwiScheme(
        code="SS.009",
        title="Penyajian Informasi Kinerja Keuangan Lembaga Pengelola",
        scheme_type="Klaster",
        level=9,
        node="node-e",
        role="keuangan",
        domain="Keuangan",
        competencies=(
            "Analisis kinerja keuangan lembaga nazhir level ahli",
            "Penyusunan metrik kinerja & rasio efisiensi pengelolaan",
            "Analisis tren surplus wakaf & kepatuhan porsi nazhir <= 10%",
            "Penyajian indikator dashboard keuangan real-time",
        ),
        required_inputs=("gross_yield", "direct_expenses", "nazhir_share_amount"),
        expected_evidence=("financial_performance_metrics", "nazhir_share_compliance_check"),
        odoo_models=("waqf.nazhir.share", "waqf.psak112.report.wizard"),
    ),
    "SS.010": LspBwiScheme(
        code="SS.010",
        title="Penyusunan Laporan Keuangan Lembaga Pengelola",
        scheme_type="Klaster",
        level=9,
        node="node-e",
        role="keuangan",
        domain="Keuangan",
        competencies=(
            "Penyusunan laporan keuangan standar PSAK 112 & PSAK 412",
            "Pemisahan akun wakaf abadi, temporer, hasil, dan infak",
            "Generasi jejak audit (audit trail) hash kriptografis",
            "Pelaporan kepatuhan kepada BWI dan pemangku kepentingan",
        ),
        required_inputs=("waqf_account_code", "infak_account_code", "period"),
        expected_evidence=("psak112_financial_summary", "sha256_audit_trail"),
        odoo_models=("waqf.nazhir.share", "waqf.psak112.report.wizard"),
    ),
}

CLUSTER_NODES: Dict[str, ClusterNode] = {
    "node-a": ClusterNode(
        node_id="node-a",
        label="Node A (gmktec)",
        hardware="GMKtec NucBox K8 Plus (Ryzen 7 8845HS, 12GB RAM, 1TB NVMe)",
        default_host="100.101.211.85",
        env_var="NODE_A_HOST",
        role="pengembangan",
        schemes=("SS.001", "SS.002"),
        agent_port=8101,
        max_ram_gb=12,
        lightweight_only=False,
        supports_ollama=False,
        services=("postgres", "odoo", "n8n", "prometheus", "grafana", "loki", "hermes-pengembangan"),
    ),
    "node-b": ClusterNode(
        node_id="node-b",
        label="Node B (rog)",
        hardware="ASUS ROG Strix GL504GM (i7-8750H, 16GB RAM, GTX 1060, 98GB SSD)",
        default_host="100.71.78.45",
        env_var="NODE_B_HOST",
        role="penerimaan",
        schemes=("SS.003", "SS.004"),
        agent_port=8102,
        max_ram_gb=16,
        lightweight_only=False,
        supports_ollama=True,
        services=("hermes-penerimaan", "ollama", "promtail", "node-exporter"),
    ),
    "node-c": ClusterNode(
        node_id="node-c",
        label="Node C (msi)",
        hardware="MSI Bravo 15 A4DDR (Ryzen 7 4800H, 8GB RAM, RX 5500M, 500GB SSD)",
        default_host="100.65.222.9",
        env_var="NODE_C_HOST",
        role="penjagaan",
        schemes=("SS.005", "SS.006"),
        agent_port=8103,
        max_ram_gb=8,
        lightweight_only=True,
        supports_ollama=False,
        services=("hermes-penjagaan", "mqtt-broker", "node-exporter"),
    ),
    "node-d": ClusterNode(
        node_id="node-d",
        label="Node D (zenbook)",
        hardware="ZenBook 14 UX433FA (i7-8565U, 16GB RAM, 512GB NVMe)",
        default_host="100.115.177.88",
        env_var="NODE_D_HOST",
        role="penyaluran",
        schemes=("SS.007", "SS.008"),
        agent_port=8104,
        max_ram_gb=16,
        lightweight_only=False,
        supports_ollama=True,
        services=("hermes-penyaluran", "ollama", "node-exporter"),
    ),
    "node-e": ClusterNode(
        node_id="node-e",
        label="Node E (macbook-pro)",
        hardware="MacBook Pro M4 (Apple M4 ARM64, 16GB RAM, 1.8TB SSD)",
        default_host="100.86.164.2",
        env_var="NODE_E_HOST",
        role="keuangan",
        schemes=("SS.009", "SS.010"),
        agent_port=8105,
        max_ram_gb=16,
        lightweight_only=False,
        supports_ollama=True,
        services=("hermes-keuangan", "ollama-primary", "9router", "node-exporter"),
    ),
    "node-f": ClusterNode(
        node_id="node-f",
        label="Node F (chuwi)",
        hardware="Chuwi MiniBook (Linux Kiosk Display)",
        default_host="100.109.244.60",
        env_var="NODE_F_HOST",
        role="display",
        schemes=(),
        agent_port=None,
        max_ram_gb=12,
        lightweight_only=True,
        supports_ollama=False,
        services=("dashboard-kiosk",),
    ),
}

FAILOVER_MAP: Dict[str, FailoverRule] = {
    "node-a": FailoverRule(
        primary_node="node-a",
        fallback_node="node-e",
        secondary_fallback="node-d",
        impact="Odoo & Postgres failover ke MacBook M4; latensi portal naik sementara",
    ),
    "node-b": FailoverRule(
        primary_node="node-b",
        fallback_node="node-d",
        secondary_fallback="node-e",
        impact="Verifikasi penerimaan SS.003+004 pindah ke ZenBook (Ollama secondary)",
    ),
    "node-c": FailoverRule(
        primary_node="node-c",
        fallback_node="node-a",
        secondary_fallback="node-d",
        impact="Monitoring penjagaan & MQTT digest dialihkan ke Node A",
    ),
    "node-d": FailoverRule(
        primary_node="node-d",
        fallback_node="node-b",
        secondary_fallback="node-e",
        impact="Penyaluran SS.007+008 pindah ke Node B (16GB RAM mencukupi)",
    ),
    "node-e": FailoverRule(
        primary_node="node-e",
        fallback_node="node-d",
        secondary_fallback="node-b",
        impact="Analitik SS.009+010 pindah ke ZenBook; Ollama secondary jadi primary",
    ),
    "node-f": FailoverRule(
        primary_node="node-f",
        fallback_node="node-a",
        secondary_fallback="node-e",
        impact="Dashboard Grafana tetap dapat diakses via browser/VNC node lain",
    ),
}

ROLE_TO_NODE: Dict[str, str] = {
    node.role: node.node_id for node in CLUSTER_NODES.values() if node.schemes
}


def get_scheme(code: str) -> LspBwiScheme:
    """Return an LSP BWI scheme definition by code (e.g. 'SS.001')."""
    normalized = code.strip().upper()
    if normalized not in LSP_BWI_SCHEMES:
        raise KeyError(f"Unknown LSP BWI scheme code: {code}")
    return LSP_BWI_SCHEMES[normalized]


def get_schemes_for_role(role: str) -> List[LspBwiScheme]:
    """Return all LSP BWI schemes handled by an agent role."""
    normalized = role.strip().lower()
    return [scheme for scheme in LSP_BWI_SCHEMES.values() if scheme.role == normalized]


def get_node(node_id: str) -> ClusterNode:
    """Return cluster node specification by ID (e.g. 'node-a')."""
    normalized = node_id.strip().lower()
    if normalized not in CLUSTER_NODES:
        raise KeyError(f"Unknown cluster node: {node_id}")
    return CLUSTER_NODES[normalized]


def resolve_target_node(primary_node: str, offline_nodes: Optional[Iterable[str]] = None) -> Tuple[str, bool, Optional[str]]:
    """Resolve active execution node considering offline nodes and failover rules.

    Returns (target_node_id, failovered, impact_note).
    """
    offline = {n.strip().lower() for n in (offline_nodes or ()) if n.strip()}
    primary = primary_node.strip().lower()
    if primary not in CLUSTER_NODES:
        raise KeyError(f"Unknown primary node: {primary_node}")
    if primary not in offline:
        return primary, False, None

    rule = FAILOVER_MAP[primary]
    for candidate in (rule.fallback_node, rule.secondary_fallback):
        if candidate and candidate not in offline:
            return candidate, True, rule.impact
    raise RuntimeError(f"No healthy failover target available for {primary}; offline={sorted(offline)}")


def export_manifest_dict() -> Dict[str, object]:
    """Build a JSON-serializable manifest of schemes, nodes, and failover strategy."""
    return {
        "project": "WAQF — Waqf Agentic Workflow",
        "standard": "LSP BWI (SS.001-SS.010) + UU No. 41/2004 + PSAK 112/412",
        "scheme_count": len(LSP_BWI_SCHEMES),
        "schemes": {code: asdict(scheme) for code, scheme in LSP_BWI_SCHEMES.items()},
        "nodes": {
            node_id: {
                **asdict(node),
                "resolved_host": node.host,
            }
            for node_id, node in CLUSTER_NODES.items()
        },
        "failover_map": {node_id: asdict(rule) for node_id, rule in FAILOVER_MAP.items()},
    }
