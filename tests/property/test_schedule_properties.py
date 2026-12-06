"""Hypothesis property-based tests for schedule and cash-flow invariants."""

from datetime import date, timedelta
from decimal import Decimal
from uuid import uuid4

from hypothesis import given
from hypothesis import strategies as st

from bondiq.cashflows import generate_cash_flows
from bondiq.domain import (
    BondInstrument,
    CashFlowType,
    CouponFrequency,
    DayCountConvention,
    ScheduleGenerationRule,
    StubPolicy,
)
from bondiq.schedule import generate_coupon_schedule

SIMPLE_CONVENTIONS = [
    DayCountConvention.ACT_360,
    DayCountConvention.ACT_365_FIXED,
    DayCountConvention.ACT_ACT_ISDA,
    DayCountConvention.ACT_ACT_ICMA,
    DayCountConvention.THIRTY_360_US,
    DayCountConvention.THIRTY_E_360,
]


@given(
    issue_date=st.dates(min_value=date(2000, 1, 1), max_value=date(2035, 1, 1)),
    term_days=st.integers(min_value=400, max_value=3650),
    frequency=st.sampled_from(list(CouponFrequency)),
    convention=st.sampled_from(SIMPLE_CONVENTIONS),
    rule=st.sampled_from(list(ScheduleGenerationRule)),
    stub_policy=st.sampled_from(list(StubPolicy)),
    eom=st.booleans(),
    face_value=st.decimals(min_value=Decimal("100"), max_value=Decimal("1000000"), places=2),
    coupon_rate=st.decimals(min_value=Decimal("0"), max_value=Decimal("0.20"), places=4),
)
def test_schedule_and_cashflow_invariants(
    issue_date: date,
    term_days: int,
    frequency: CouponFrequency,
    convention: DayCountConvention,
    rule: ScheduleGenerationRule,
    stub_policy: StubPolicy,
    eom: bool,
    face_value: Decimal,
    coupon_rate: Decimal,
) -> None:
    maturity_date = issue_date + timedelta(days=term_days)
    bond = BondInstrument(
        bond_id=uuid4(),
        name="Property Bond",
        currency="USD",
        face_value=face_value,
        coupon_rate=coupon_rate,
        coupon_frequency=frequency,
        issue_date=issue_date,
        maturity_date=maturity_date,
        day_count_convention=convention,
        schedule_generation_rule=rule,
        stub_policy=stub_policy,
        end_of_month_rule=eom,
    )

    schedule1 = generate_coupon_schedule(bond)
    schedule2 = generate_coupon_schedule(bond)
    assert schedule1 == schedule2  # Deterministic

    assert schedule1.periods[0].accrual_start == issue_date
    assert schedule1.periods[-1].accrual_end == maturity_date

    for idx, p in enumerate(schedule1.periods, start=1):
        assert p.period_number == idx
        assert p.accrual_start < p.accrual_end
        assert issue_date <= p.accrual_start < p.accrual_end <= maturity_date
        if idx > 1:
            assert p.accrual_start == schedule1.periods[idx - 2].accrual_end

    cfs1 = generate_cash_flows(bond, schedule1)
    cfs2 = generate_cash_flows(bond, schedule2)
    assert cfs1 == cfs2  # Deterministic

    principal_events = [cf for cf in cfs1 if cf.principal_amount > Decimal("0")]
    assert len(principal_events) == 1
    assert principal_events[0].payment_date == maturity_date
    assert principal_events[0].principal_amount == face_value

    for cf in cfs1:
        assert cf.total_amount == cf.coupon_amount + cf.principal_amount
        assert cf.accrual_end > cf.accrual_start
        if cf.payment_date == maturity_date and coupon_rate == Decimal("0"):
            assert cf.cash_flow_type == CashFlowType.PRINCIPAL
