"""Unit tests for accrued interest, clean/dirty pricing, YTM, duration, convexity, and DV01."""

from datetime import date
from decimal import Decimal
from uuid import uuid4

import pytest

from bondiq.domain import (
    BondInstrument,
    CouponFrequency,
    DayCountConvention,
    ScheduleGenerationRule,
    StubPolicy,
)
from bondiq.pricing import (
    YieldSolverError,
    calculate_accrued_interest,
    calculate_convexity,
    calculate_duration,
    calculate_dv01,
    calculate_risk_metrics,
    price_bond,
    solve_ytm,
)


def _sample_bond(
    *,
    face: str = "1000.00",
    coupon: str = "0.05",
    freq: CouponFrequency = CouponFrequency.SEMIANNUAL,
    issue: date = date(2024, 1, 15),
    maturity: date = date(2026, 1, 15),
    conv: DayCountConvention = DayCountConvention.ACT_ACT_ICMA,
    rule: ScheduleGenerationRule = ScheduleGenerationRule.BACKWARD,
    stub_policy: StubPolicy = StubPolicy.SHORT,
) -> BondInstrument:
    return BondInstrument(
        bond_id=uuid4(),
        name="Test Pricing Bond",
        currency="USD",
        face_value=Decimal(face),
        coupon_rate=Decimal(coupon),
        coupon_frequency=freq,
        issue_date=issue,
        maturity_date=maturity,
        day_count_convention=conv,
        schedule_generation_rule=rule,
        stub_policy=stub_policy,
    )


def test_accrued_interest_on_coupon_date_and_between_dates() -> None:
    bond = _sample_bond()
    # On issue date -> 0 accrued
    res_issue = calculate_accrued_interest(bond, date(2024, 1, 15))
    assert res_issue.accrued_interest == Decimal("0.00")

    # On coupon date 2024-07-15 -> 0 accrued (no double counting)
    res_cpn = calculate_accrued_interest(bond, date(2024, 7, 15))
    assert res_cpn.accrued_interest == Decimal("0.00")
    assert res_cpn.previous_coupon_date == date(2024, 7, 15)
    assert res_cpn.next_coupon_date == date(2025, 1, 15)

    # Between coupon dates (mid-period)
    res_mid = calculate_accrued_interest(bond, date(2024, 4, 15))
    assert res_mid.accrued_interest > Decimal("0.00")
    assert res_mid.accrued_interest < Decimal("25.00")


def test_accrued_interest_zero_coupon_and_all_conventions() -> None:
    zero_bond = _sample_bond(coupon="0")
    assert calculate_accrued_interest(zero_bond, date(2024, 4, 15)).accrued_interest == Decimal(
        "0.00"
    )

    for conv in DayCountConvention:
        bond = _sample_bond(conv=conv)
        res = calculate_accrued_interest(bond, date(2024, 4, 15))
        assert res.accrued_interest > Decimal("0.00")


def test_par_premium_discount_and_zero_coupon_pricing() -> None:
    bond = _sample_bond(coupon="0.05")
    # Par bond on coupon date at yield == coupon rate -> dirty == clean == face_value
    par = price_bond(bond, date(2024, 1, 15), Decimal("0.05"))
    assert par.dirty_price == Decimal("1000.00")
    assert par.clean_price == Decimal("1000.00")
    assert par.accrued_interest == Decimal("0.00")

    # Higher yield -> discount
    disc = price_bond(bond, date(2024, 4, 15), Decimal("0.07"))
    assert disc.clean_price < Decimal("1000.00")
    assert disc.dirty_price == disc.clean_price + disc.accrued_interest

    # Lower yield -> premium
    prem = price_bond(bond, date(2024, 4, 15), Decimal("0.03"))
    assert prem.clean_price > Decimal("1000.00")
    assert prem.dirty_price == prem.clean_price + prem.accrued_interest

    # Zero-coupon bond
    zcb = _sample_bond(coupon="0", conv=DayCountConvention.ACT_365_FIXED)
    zcb_price = price_bond(zcb, date(2024, 1, 15), Decimal("0.05"))
    assert zcb_price.accrued_interest == Decimal("0.00")
    assert zcb_price.clean_price == zcb_price.dirty_price
    assert zcb_price.dirty_price < Decimal("1000.00")


def test_ytm_solver_par_premium_discount_zero_and_negative_yields() -> None:
    bond = _sample_bond(coupon="0.05")
    settle = date(2024, 4, 15)

    for target_y in (
        Decimal("-0.015"),
        Decimal("0.00"),
        Decimal("0.03"),
        Decimal("0.05"),
        Decimal("0.085"),
    ):
        priced = price_bond(bond, settle, target_y)
        solved = solve_ytm(bond, settle, dirty_price=priced.unrounded_dirty_price)
        assert solved.converged is True
        assert abs(solved.annual_ytm - target_y) < Decimal("1e-8")

        solved_from_clean = solve_ytm(bond, settle, clean_price=priced.unrounded_clean_price)
        assert abs(solved_from_clean.annual_ytm - target_y) < Decimal("1e-8")


def test_ytm_solver_rejects_invalid_or_unbracketed_inputs() -> None:
    bond = _sample_bond()
    with pytest.raises(YieldSolverError):
        solve_ytm(bond, date(2024, 4, 15))
    with pytest.raises(YieldSolverError):
        solve_ytm(bond, date(2024, 4, 15), dirty_price=Decimal("1000"), clean_price=Decimal("990"))
    with pytest.raises(YieldSolverError):
        solve_ytm(bond, date(2024, 4, 15), dirty_price=Decimal("-10"))


def test_duration_convexity_and_dv01_against_finite_differences() -> None:
    bond = _sample_bond(coupon="0.05")
    settle = date(2024, 4, 15)
    y = Decimal("0.05")

    mac, mod = calculate_duration(bond, settle, y)
    assert Decimal("0") < mod < mac

    # Zero-yield case: Modified == Macaulay
    mac0, mod0 = calculate_duration(bond, settle, Decimal("0"))
    assert mac0 == mod0

    # Analytical convexity vs central finite difference
    conv = calculate_convexity(bond, settle, y)
    dy = Decimal("0.0001")
    p0 = float(price_bond(bond, settle, y).unrounded_dirty_price)
    p_up = float(price_bond(bond, settle, y + dy).unrounded_dirty_price)
    p_dn = float(price_bond(bond, settle, y - dy).unrounded_dirty_price)
    fd_conv = (p_up - 2.0 * p0 + p_dn) / (p0 * float(dy) ** 2)
    assert float(conv) == pytest.approx(fd_conv, rel=1e-4)

    # DV01 vs duration approximation
    dv01, signed_1bp = calculate_dv01(bond, settle, y)
    assert dv01 > Decimal("0")
    assert signed_1bp == -dv01
    approx_dv01 = float(mod) * p0 * 0.0001
    assert float(dv01) == pytest.approx(approx_dv01, abs=0.01)

    risk = calculate_risk_metrics(bond, settle, y)
    assert risk.macaulay_duration == mac
    assert risk.convexity == conv
    assert risk.dv01 == dv01
