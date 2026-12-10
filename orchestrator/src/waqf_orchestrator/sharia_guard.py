"""Sharia & regulatory compliance guardrails for Indonesian Waqf orchestration.

Enforces:
- UU No. 41 Tahun 2004 Pasal 12 (Nazhir share <= 10% of net yield)
- 100% Waqf principal preservation (payment gateway MDR fee subsidized via infak)
- Unidentified deposit prevention (metadata & ikrar wakif mandatory)
- AIW / APAIW completeness for immovable assets (PPAIW + 2 witnesses)
- PSAK 112 / PSAK 412 fund & account segregation
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List


@dataclass
class ComplianceResult:
    """Outcome of deterministic Sharia and regulatory validation."""

    passed: bool
    violations: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    regulations_checked: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class ShariaGuard:
    """Deterministic compliance checks executed before and after agent stages."""

    MAX_NAZHIR_SHARE_RATIO = 0.10
    IMMOVABLE_TYPES = {"tanah", "bangunan", "immovable", "benda_tidak_bergerak"}
    VALID_FUND_CATEGORIES = {"wakaf_abadi", "wakaf_temporer", "hasil_wakaf", "infak_operasional"}

    @staticmethod
    def check_principal_integrity(
        gross_amount: float,
        mdr_fee: float = 0.0,
        subsidy_from_infak: float = 0.0,
        net_recorded_principal: float | None = None,
    ) -> ComplianceResult:
        """Verify waqf principal remains 100% intact despite payment gateway MDR fees."""
        violations: List[str] = []
        warnings: List[str] = []
        checked = ["Prinsip Keutuhan Pokok Wakaf 100%", "Solusi Friksi MDR Fee ANI"]

        if gross_amount <= 0:
            violations.append("Nominal pokok wakaf (gross_amount) harus lebih besar dari 0.")
        if mdr_fee < 0 or subsidy_from_infak < 0:
            violations.append("Biaya MDR dan subsidi infak tidak boleh bernilai negatif.")

        effective_net = (
            net_recorded_principal
            if net_recorded_principal is not None
            else (gross_amount - mdr_fee + subsidy_from_infak)
        )

        if mdr_fee > subsidy_from_infak:
            shortfall = round(mdr_fee - subsidy_from_infak, 2)
            violations.append(
                f"Potongan MDR ({mdr_fee:.2f}) melebihi talangan subsidi infak ({subsidy_from_infak:.2f}); "
                f"kekurangan {shortfall:.2f} wajib ditalangi infak operasional agar pokok wakaf utuh 100%."
            )
        if effective_net + 1e-6 < gross_amount:
            violations.append(
                f"Pokok wakaf tercatat ({effective_net:.2f}) kurang dari nominal ikrar ({gross_amount:.2f})."
            )
        if mdr_fee > 0 and subsidy_from_infak > mdr_fee:
            warnings.append("Subsidi infak melebihi biaya MDR; catat kelebihannya sebagai infak operasional terpisah.")

        return ComplianceResult(
            passed=len(violations) == 0,
            violations=violations,
            warnings=warnings,
            regulations_checked=checked,
        )

    @classmethod
    def check_nazhir_share(cls, net_yield: float, nazhir_share_amount: float) -> ComplianceResult:
        """Enforce UU No. 41/2004 Pasal 12: Nazhir share cannot exceed 10% of net yield."""
        violations: List[str] = []
        warnings: List[str] = []
        checked = ["UU No. 41/2004 Pasal 12 (Maksimal Hak Nazhir 10%)"]

        if nazhir_share_amount < 0:
            violations.append("Alokasi imbalan nazhir tidak boleh negatif.")
        elif net_yield <= 0:
            if nazhir_share_amount > 0:
                violations.append(
                    "Hak imbalan nazhir tidak boleh dialokasikan ketika hasil bersih pengelolaan <= 0."
                )
        else:
            max_allowed = net_yield * cls.MAX_NAZHIR_SHARE_RATIO
            if nazhir_share_amount > max_allowed + 1e-6:
                pct = (nazhir_share_amount / net_yield) * 100.0
                violations.append(
                    f"Alokasi imbalan nazhir {pct:.2f}% ({nazhir_share_amount:.2f}) melebihi batas maksimal "
                    f"10% hasil bersih ({max_allowed:.2f}) sesuai UU No. 41/2004 Pasal 12."
                )
            elif nazhir_share_amount == 0:
                warnings.append("Alokasi hak nazhir bernilai 0; pastikan biaya operasional dicatat sesuai PSAK 112.")

        return ComplianceResult(
            passed=len(violations) == 0,
            violations=violations,
            warnings=warnings,
            regulations_checked=checked,
        )

    @classmethod
    def check_pledge_compliance(cls, pledge: Dict[str, Any]) -> ComplianceResult:
        """Prevent unidentified deposits and validate AIW/APAIW statutory requirements."""
        violations: List[str] = []
        warnings: List[str] = []
        checked = [
            "Pencegahan Unidentified Deposit LKS-PWU",
            "UU No. 41/2004 & PP No. 42/2006 (AIW/APAIW, PPAIW, 2 Saksi)",
        ]

        wakif_name = str(pledge.get("wakif_name") or "").strip()
        ikrar_text = str(pledge.get("ikrar_text") or "").strip()
        ikrar_verified = bool(pledge.get("ikrar_verified", False))
        waqf_type = str(pledge.get("waqf_type") or "").strip().lower()
        account_type = str(pledge.get("account_type") or "").strip().lower()

        if not wakif_name:
            violations.append("Unidentified Deposit ditolak: nama wakif (wakif_name) wajib tersedia.")
        if not ikrar_text and not ikrar_verified:
            violations.append("Unidentified Deposit ditolak: metadata ikrar wakif wajib terverifikasi sebelum mutasi diakui.")
        if not waqf_type:
            violations.append("Jenis harta benda wakaf (waqf_type) wajib diisi.")
        if not account_type or account_type not in cls.VALID_FUND_CATEGORIES:
            violations.append(
                f"Akun akad (account_type) harus salah satu dari {sorted(cls.VALID_FUND_CATEGORIES)}."
            )

        if waqf_type in cls.IMMOVABLE_TYPES:
            if not str(pledge.get("ppaiw_name") or "").strip():
                violations.append("Harta tidak bergerak wajib mencantumkan nama PPAIW (KUA/Notaris).")
            if not str(pledge.get("witness_1_name") or "").strip() or not str(pledge.get("witness_2_name") or "").strip():
                violations.append("AIW/APAIW harta tidak bergerak wajib memiliki 2 orang saksi (witness_1_name & witness_2_name).")

        if pledge.get("pledge_type") and str(pledge["pledge_type"]).lower() not in {"aiw", "apaiw"}:
            warnings.append("pledge_type sebaiknya bernilai 'aiw' atau 'apaiw' sesuai skema model waqf.pledge.")

        return ComplianceResult(
            passed=len(violations) == 0,
            violations=violations,
            warnings=warnings,
            regulations_checked=checked,
        )

    @classmethod
    def check_account_segregation(
        cls,
        waqf_account_code: str,
        infak_account_code: str,
        fund_category: str = "wakaf_abadi",
    ) -> ComplianceResult:
        """Enforce PSAK 112 / PSAK 412 separation of waqf principal and operational infak accounts."""
        violations: List[str] = []
        warnings: List[str] = []
        checked = ["PSAK 112 & PSAK 412 Pemisahan Akun Wakaf dan Infak"]

        waqf_code = str(waqf_account_code or "").strip()
        infak_code = str(infak_account_code or "").strip()
        category = str(fund_category or "").strip().lower()

        if not waqf_code or not infak_code:
            violations.append("Kode akun wakaf (waqf_account_code) dan infak (infak_account_code) wajib diisi.")
        elif waqf_code == infak_code:
            violations.append(
                f"Pelanggaran PSAK 112/412: akun wakaf ({waqf_code}) tidak boleh digabung dengan akun infak ({infak_code})."
            )

        if category not in cls.VALID_FUND_CATEGORIES:
            violations.append(f"Kategori dana '{fund_category}' tidak valid untuk pelaporan PSAK 112/412.")

        return ComplianceResult(
            passed=len(violations) == 0,
            violations=violations,
            warnings=warnings,
            regulations_checked=checked,
        )

    @classmethod
    def evaluate_payload(cls, stage: str, payload: Dict[str, Any]) -> ComplianceResult:
        """Run all relevant Sharia checks for a workflow stage or standalone validation payload."""
        normalized_stage = stage.strip().lower()
        results: List[ComplianceResult] = []

        if normalized_stage in {"penerimaan", "ss.003", "ss.004", "all"} or "wakif_name" in payload:
            results.append(cls.check_pledge_compliance(payload))

        if normalized_stage in {"penerimaan", "ss.003", "ss.004", "all"} or "gross_amount" in payload:
            if "gross_amount" in payload:
                results.append(
                    cls.check_principal_integrity(
                        gross_amount=float(payload.get("gross_amount", 0.0)),
                        mdr_fee=float(payload.get("mdr_fee", 0.0)),
                        subsidy_from_infak=float(payload.get("subsidy_from_infak", 0.0)),
                        net_recorded_principal=(
                            float(payload["net_recorded_principal"])
                            if payload.get("net_recorded_principal") is not None
                            else None
                        ),
                    )
                )

        if normalized_stage in {"keuangan", "ss.009", "ss.010", "all"} or (
            "net_yield" in payload or "nazhir_share_amount" in payload
        ):
            if "net_yield" in payload or "nazhir_share_amount" in payload:
                gross_y = float(payload.get("gross_yield", payload.get("net_yield", 0.0)))
                direct_exp = float(payload.get("direct_expenses", 0.0))
                net_y = float(payload.get("net_yield", gross_y - direct_exp))
                nazhir_amt = float(payload.get("nazhir_share_amount", 0.0))
                results.append(cls.check_nazhir_share(net_yield=net_y, nazhir_share_amount=nazhir_amt))

        if normalized_stage in {"keuangan", "ss.010", "all"} or (
            "waqf_account_code" in payload or "infak_account_code" in payload
        ):
            if "waqf_account_code" in payload or "infak_account_code" in payload:
                results.append(
                    cls.check_account_segregation(
                        waqf_account_code=str(payload.get("waqf_account_code", "")),
                        infak_account_code=str(payload.get("infak_account_code", "")),
                        fund_category=str(payload.get("account_type", payload.get("fund_category", "wakaf_abadi"))),
                    )
                )

        if not results:
            return ComplianceResult(
                passed=True,
                warnings=[f"Tidak ada aturan finansial spesifik yang dipicu untuk stage '{stage}'."],
                regulations_checked=["General Sharia Sanity Check"],
            )

        merged_violations: List[str] = []
        merged_warnings: List[str] = []
        merged_regs: List[str] = []
        for res in results:
            merged_violations.extend(res.violations)
            merged_warnings.extend(res.warnings)
            for reg in res.regulations_checked:
                if reg not in merged_regs:
                    merged_regs.append(reg)

        return ComplianceResult(
            passed=len(merged_violations) == 0,
            violations=merged_violations,
            warnings=merged_warnings,
            regulations_checked=merged_regs,
        )
