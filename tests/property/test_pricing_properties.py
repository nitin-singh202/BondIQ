"""Hypothesis property-based tests for pricing, YTM, duration, and DV01 invariants."""

from datetime import date, timedelta
from decimal import Decimal
from uuid import uuid4

from hypothesis import given, settings
from hypothesis import strategies as st

from bondiq.domain import BondInstrument, CouponFrequency, DayCountConvention
from bondiq.pricing import calculate_risk_metrics, price_bond, solve_ytm


@settings(max_examples=25, deadline=None)
@given(
    issue_date=st.dates(min_value=date(2020, 1, 1), max_value=date(2030, 1, 1)),
    term_days=st.integers(min_value=365, max_value=2500),
    settle_offset=st.integers(min_value=0, max_value=300),
    frequency=st.sampled_from(list(CouponFrequency)),
    convention=st.sampled_from(
        [
            DayCountConvention.ACT_360,
            DayCountConvention.ACT_365_FIXED,
            DayCountConvention.ACT_ACT_ISDA,
            DayCountConvention.ACT_ACT_ICMA,
            DayCountConvention.THIRTY_360_US,
            DayCountConvention.THIRTY_E_360,
        ]
    ),
    coupon_rate=st.decimals(min_value=Decimal("0"), max_value=Decimal("0.12"), places=4),
    yield_rate=st.decimals(min_value=Decimal("0.005"), max_value=Decimal("0.15"), places=4),
)
def test_pricing_and_risk_invariants(
    issue_date: date,
    term_days: int,
    settle_offset: int,
    frequency: CouponFrequency,
    convention: DayCountConvention,
    coupon_rate: Decimal,
    yield_rate: Decimal,
) -> None:
    maturity_date = issue_date + timedelta(days=term_days)
    settlement_date = issue_date + timedelta(days=settle_offset)

    bond = BondInstrument(
        bond_id=uuid4(),
        name="Property Pricing Bond",
        currency="USD",
        face_value=Decimal("1000.00"),
        coupon_rate=coupon_rate,
        coupon_frequency=frequency,
        issue_date=issue_date,
        maturity_date=maturity_date,
        day_count_convention=convention,
    )

    p1 = price_bond(bond, settlement_date, yield_rate)
    p2 = price_bond(bond, settlement_date, yield_rate)
    assert p1 == p2  # Determinism
    assert p1.dirty_price == p1.clean_price + p1.accrued_interest  # Rounded identity

    # Monotonicity: higher yield -> lower dirty price
    p_higher = price_bond(bond, settlement_date, yield_rate + Decimal("0.01"))
    assert p_higher.unrounded_dirty_price < p1.unrounded_dirty_price

    # YTM round-trip
    ytm_res = solve_ytm(bond, settlement_date, dirty_price=p1.unrounded_dirty_price)
    assert abs(ytm_res.annual_ytm - yield_rate) < Decimal("1e-7")

    # Risk invariants
    risk = calculate_risk_metrics(bond, settlement_date, yield_rate)
    assert risk.macaulay_duration >= Decimal("0")
    assert risk.modified_duration >= Decimal("0")
    assert risk.modified_duration <= risk.macaulay_duration
    assert risk.dv01 >= Decimal("0")
