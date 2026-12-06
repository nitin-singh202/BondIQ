"""Adversarial and invalid-input tests for the pricing and risk engine."""

from datetime import date
from decimal import Decimal
from uuid import uuid4

import pytest

from bondiq.domain import BondInstrument, CouponFrequency, DayCountConvention
from bondiq.pricing import (
    InvalidSettlementDateError,
    InvalidYieldError,
    YieldSolverError,
    calculate_duration,
    price_bond,
    solve_ytm,
)


def _bond() -> BondInstrument:
    return BondInstrument(
        bond_id=uuid4(),
        name="Adversarial Bond",
        currency="USD",
        face_value=Decimal("1000"),
        coupon_rate=Decimal("0.05"),
        coupon_frequency=CouponFrequency.SEMIANNUAL,
        issue_date=date(2024, 1, 15),
        maturity_date=date(2026, 1, 15),
        day_count_convention=DayCountConvention.ACT_ACT_ICMA,
    )


@pytest.mark.parametrize(
    "bad_settlement",
    [date(2024, 1, 14), date(2026, 1, 15), date(2026, 1, 16)],
)
def test_invalid_settlement_dates_rejected(bad_settlement: date) -> None:
    bond = _bond()
    with pytest.raises(InvalidSettlementDateError):
        price_bond(bond, bad_settlement, Decimal("0.05"))


@pytest.mark.parametrize(
    "bad_yield",
    [
        Decimal("-2.0"),  # 1 + (-2)/2 == 0
        Decimal("-2.5"),  # 1 + (-2.5)/2 < 0
        Decimal("NaN"),
        Decimal("Infinity"),
        0.05,  # float rejected at pricer boundary
    ],
)
def test_invalid_yield_values_rejected(bad_yield: object) -> None:
    bond = _bond()
    with pytest.raises(InvalidYieldError):
        price_bond(bond, date(2024, 4, 15), bad_yield)  # type: ignore[arg-type]


def test_duration_rejects_invalid_yield_domain() -> None:
    bond = _bond()
    with pytest.raises(InvalidYieldError):
        calculate_duration(bond, date(2024, 4, 15), Decimal("-2.0"))


def test_ytm_rejects_non_finite_or_zero_price() -> None:
    bond = _bond()
    for bad_price in (Decimal("0"), Decimal("-50"), Decimal("NaN"), Decimal("Infinity")):
        with pytest.raises(YieldSolverError):
            solve_ytm(bond, date(2024, 4, 15), dirty_price=bad_price)
