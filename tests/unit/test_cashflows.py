"""Unit tests for deterministic cash-flow generation and monetary rounding."""

from datetime import date
from decimal import Decimal
from uuid import uuid4

import pytest

from bondiq.cashflows import generate_cash_flows, quantize_monetary
from bondiq.domain import (
    BondInstrument,
    CashFlowGenerationError,
    CashFlowType,
    CouponFrequency,
    DayCountConvention,
    ScheduleGenerationRule,
    StubPolicy,
)
from bondiq.schedule import generate_coupon_schedule


def test_regular_semiannual_bond_cash_flows() -> None:
    bond = BondInstrument(
        bond_id=uuid4(),
        name="USD 5% Semi",
        currency="USD",
        face_value=Decimal("1000.00"),
        coupon_rate=Decimal("0.05"),
        coupon_frequency=CouponFrequency.SEMIANNUAL,
        issue_date=date(2024, 1, 15),
        maturity_date=date(2026, 1, 15),
        day_count_convention=DayCountConvention.THIRTY_360_US,
    )
    schedule = generate_coupon_schedule(bond)
    cfs = generate_cash_flows(bond, schedule)

    assert len(cfs) == 4
    for cf in cfs[:-1]:
        assert cf.coupon_amount == Decimal("25.00")
        assert cf.principal_amount == Decimal("0.00")
        assert cf.total_amount == Decimal("25.00")
        assert cf.cash_flow_type == CashFlowType.COUPON

    final = cfs[-1]
    assert final.coupon_amount == Decimal("25.00")
    assert final.principal_amount == Decimal("1000.00")
    assert final.total_amount == Decimal("1025.00")
    assert final.cash_flow_type == CashFlowType.COUPON_AND_PRINCIPAL


def test_irregular_stub_uses_actual_year_fraction() -> None:
    bond = BondInstrument(
        bond_id=uuid4(),
        name="Short First ICMA",
        currency="USD",
        face_value=Decimal("1000.00"),
        coupon_rate=Decimal("0.06"),
        coupon_frequency=CouponFrequency.SEMIANNUAL,
        issue_date=date(2024, 3, 15),
        maturity_date=date(2025, 7, 15),
        day_count_convention=DayCountConvention.ACT_ACT_ICMA,
        schedule_generation_rule=ScheduleGenerationRule.BACKWARD,
        stub_policy=StubPolicy.SHORT,
    )
    schedule = generate_coupon_schedule(bond)
    cfs = generate_cash_flows(bond, schedule)

    # First stub: 122 / (182 * 2) * 1000 * 0.06 = 20.10989... -> 20.11
    assert cfs[0].coupon_amount == Decimal("20.11")
    assert cfs[0].unrounded_coupon_amount < Decimal("20.11")
    # Regular periods: 0.5 * 1000 * 0.06 = 30.00
    assert cfs[1].coupon_amount == Decimal("30.00")
    assert cfs[2].coupon_amount == Decimal("30.00")
    assert cfs[2].principal_amount == Decimal("1000.00")


def test_zero_coupon_bond_and_jpy_rounding() -> None:
    bond = BondInstrument(
        bond_id=uuid4(),
        name="JPY Zero Coupon",
        currency="JPY",
        face_value=Decimal("100000"),
        coupon_rate=Decimal("0"),
        coupon_frequency=CouponFrequency.ANNUAL,
        issue_date=date(2024, 1, 15),
        maturity_date=date(2026, 1, 15),
        day_count_convention=DayCountConvention.ACT_365_FIXED,
    )
    schedule = generate_coupon_schedule(bond)
    cfs = generate_cash_flows(bond, schedule)

    assert len(cfs) == 2
    assert cfs[0].coupon_amount == Decimal("0")
    assert cfs[0].principal_amount == Decimal("0")
    assert cfs[1].coupon_amount == Decimal("0")
    assert cfs[1].principal_amount == Decimal("100000")
    assert cfs[1].cash_flow_type == CashFlowType.PRINCIPAL

    # ROUND_HALF_UP boundary check for USD, EUR (2 decimals) and JPY (0 decimals)
    assert quantize_monetary(Decimal("12.345"), "USD") == Decimal("12.35")
    assert quantize_monetary(Decimal("12.345"), "EUR") == Decimal("12.35")
    assert quantize_monetary(Decimal("12.5"), "JPY") == Decimal("13")

    with pytest.raises(CashFlowGenerationError, match="No rounding precision"):
        quantize_monetary(Decimal("10.00"), "XYZ")


def test_mismatched_bond_and_schedule_is_rejected() -> None:
    bond_a = BondInstrument(
        bond_id=uuid4(),
        name="Bond A",
        currency="USD",
        face_value=Decimal("1000"),
        coupon_rate=Decimal("0.05"),
        coupon_frequency=CouponFrequency.ANNUAL,
        issue_date=date(2024, 1, 1),
        maturity_date=date(2026, 1, 1),
        day_count_convention=DayCountConvention.ACT_365_FIXED,
    )
    bond_b = BondInstrument(
        bond_id=uuid4(),
        name="Bond B",
        currency="USD",
        face_value=Decimal("1000"),
        coupon_rate=Decimal("0.05"),
        coupon_frequency=CouponFrequency.ANNUAL,
        issue_date=date(2024, 1, 1),
        maturity_date=date(2026, 1, 1),
        day_count_convention=DayCountConvention.ACT_365_FIXED,
    )
    schedule_b = generate_coupon_schedule(bond_b)
    with pytest.raises(CashFlowGenerationError, match="does not match"):
        generate_cash_flows(bond_a, schedule_b)
