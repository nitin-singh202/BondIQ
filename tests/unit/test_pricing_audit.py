"""Targeted numerical precision and invariant audit tests for Milestone 3."""

from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from uuid import uuid4

import pytest

from bondiq.domain import BondInstrument, CouponFrequency, DayCountConvention
from bondiq.pricing import (
    InvalidSettlementDateError,
    calculate_convexity,
    calculate_duration,
    calculate_dv01,
    price_bond,
    solve_ytm,
)


def _bond(
    *,
    face: str = "1000.00",
    coupon: str = "0.05",
    freq: CouponFrequency = CouponFrequency.SEMIANNUAL,
    conv: DayCountConvention = DayCountConvention.ACT_ACT_ICMA,
    issue: date = date(2024, 1, 15),
    maturity: date = date(2026, 1, 15),
) -> BondInstrument:
    return BondInstrument(
        bond_id=uuid4(),
        name="Audit Bond",
        currency="USD",
        face_value=Decimal(face),
        coupon_rate=Decimal(coupon),
        coupon_frequency=freq,
        issue_date=issue,
        maturity_date=maturity,
        day_count_convention=conv,
    )


def test_dv01_unrounded_precision_small_and_large_face() -> None:
    """DV01 must compute central finite differences on unrounded dirty prices."""
    settle = date(2024, 4, 15)
    y = Decimal("0.05")

    for face in ("100.00", "10000000.00"):
        bond = _bond(face=face)
        p_dn = price_bond(bond, settle, y - Decimal("0.0001")).unrounded_dirty_price
        p_up = price_bond(bond, settle, y + Decimal("0.0001")).unrounded_dirty_price
        expected_dv01 = ((p_dn - p_up) / Decimal("2")).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )

        dv01, signed_1bp = calculate_dv01(bond, settle, y)
        assert dv01 == expected_dv01
        assert signed_1bp == -dv01


@pytest.mark.parametrize(
    "target_yield",
    [
        Decimal("-1.50"),  # near -m (-2.0) compounding boundary
        Decimal("-0.05"),
        Decimal("0.000001"),
        Decimal("0.05"),
        Decimal("0.45"),
    ],
)
def test_ytm_solver_high_precision_across_valid_domain(target_yield: Decimal) -> None:
    """YTM solver recovers known yields from unrounded synthetic dirty prices."""
    bond = _bond(face="1000.00", coupon="0.05")
    settle = date(2024, 4, 15)
    priced = price_bond(bond, settle, target_yield)

    solved = solve_ytm(bond, settle, dirty_price=priced.unrounded_dirty_price)
    assert solved.converged is True
    assert abs(solved.annual_ytm - target_yield) < Decimal("1e-9")
    assert abs(solved.pricing_residual) < Decimal("1e-8")


def test_duration_and_convexity_unrounded_intermediate_consistency() -> None:
    """Monthly ACT/365_FIXED with small face verifies unrounded PV summation."""
    bond = _bond(
        face="100.00",
        coupon="0.06",
        freq=CouponFrequency.MONTHLY,
        conv=DayCountConvention.ACT_365_FIXED,
        issue=date(2024, 1, 15),
        maturity=date(2025, 1, 15),
    )
    settle = date(2024, 3, 1)
    y = Decimal("0.05")
    dy = Decimal("0.0001")

    _, mod = calculate_duration(bond, settle, y)
    conv = calculate_convexity(bond, settle, y)

    p0 = float(price_bond(bond, settle, y).unrounded_dirty_price)
    p_up = float(price_bond(bond, settle, y + dy).unrounded_dirty_price)
    p_dn = float(price_bond(bond, settle, y - dy).unrounded_dirty_price)

    fd_mod = -(p_up - p_dn) / (2.0 * float(dy) * p0)
    fd_conv = (p_up - 2.0 * p0 + p_dn) / (p0 * float(dy) ** 2)

    assert float(mod) == pytest.approx(fd_mod, rel=1e-6)
    assert float(conv) == pytest.approx(fd_conv, rel=1e-5)


def test_settlement_on_maturity_is_explicitly_rejected() -> None:
    """Settlement on or after maturity_date is rejected with InvalidSettlementDateError."""
    bond = _bond()
    with pytest.raises(InvalidSettlementDateError, match="must precede maturity_date"):
        price_bond(bond, bond.maturity_date, Decimal("0.05"))
