from __future__ import annotations

from waqf_orchestrator.sharia_guard import ShariaGuard


def test_principal_integrity_with_mdr_subsidy() -> None:
    ok_no_mdr = ShariaGuard.check_principal_integrity(gross_amount=1_000_000)
    assert ok_no_mdr.passed

    ok_subsidized = ShariaGuard.check_principal_integrity(
        gross_amount=1_000_000,
        mdr_fee=15_000,
        subsidy_from_infak=15_000,
        net_recorded_principal=1_000_000,
    )
    assert ok_subsidized.passed

    bad_shortfall = ShariaGuard.check_principal_integrity(
        gross_amount=1_000_000,
        mdr_fee=15_000,
        subsidy_from_infak=5_000,
        net_recorded_principal=990_000,
    )
    assert not bad_shortfall.passed
    assert any("MDR" in v for v in bad_shortfall.violations)


def test_nazhir_share_uu41_2004_limit() -> None:
    assert ShariaGuard.check_nazhir_share(net_yield=10_000_000, nazhir_share_amount=1_000_000).passed

    exceeded = ShariaGuard.check_nazhir_share(net_yield=10_000_000, nazhir_share_amount=1_500_000)
    assert not exceeded.passed
    assert any("10%" in v for v in exceeded.violations)

    zero_yield_bad = ShariaGuard.check_nazhir_share(net_yield=0, nazhir_share_amount=100_000)
    assert not zero_yield_bad.passed


def test_unidentified_deposit_and_immovable_aiw_rules() -> None:
    unidentified = ShariaGuard.check_pledge_compliance(
        {
            "wakif_name": "",
            "ikrar_verified": False,
            "waqf_type": "uang",
            "account_type": "wakaf_abadi",
        }
    )
    assert not unidentified.passed
    assert len(unidentified.violations) >= 2

    immovable_missing_witnesses = ShariaGuard.check_pledge_compliance(
        {
            "wakif_name": "Hj. Siti Aminah",
            "ikrar_verified": True,
            "waqf_type": "tanah",
            "account_type": "wakaf_abadi",
            "ppaiw_name": "Kepala KUA Gambir",
            "witness_1_name": "Saksi 1",
            "witness_2_name": "",
        }
    )
    assert not immovable_missing_witnesses.passed
    assert any("2 orang saksi" in v for v in immovable_missing_witnesses.violations)

    immovable_valid = ShariaGuard.check_pledge_compliance(
        {
            "wakif_name": "Hj. Siti Aminah",
            "ikrar_verified": True,
            "pledge_type": "aiw",
            "waqf_type": "tanah",
            "account_type": "wakaf_abadi",
            "ppaiw_name": "Kepala KUA Gambir",
            "witness_1_name": "Budi",
            "witness_2_name": "Hasan",
        }
    )
    assert immovable_valid.passed


def test_psak112_account_segregation() -> None:
    mixed = ShariaGuard.check_account_segregation(
        waqf_account_code="3101-SHARED",
        infak_account_code="3101-SHARED",
        fund_category="wakaf_abadi",
    )
    assert not mixed.passed
    assert any("PSAK 112/412" in v for v in mixed.violations)

    clean = ShariaGuard.check_account_segregation(
        waqf_account_code="3101-WAKAF-ABADI",
        infak_account_code="4101-INFAK-OPS",
        fund_category="wakaf_abadi",
    )
    assert clean.passed
