"""Unit tests for regular forward and backward coupon schedule generation."""

from datetime import date
from decimal import Decimal
from uuid import uuid4

import pytest

from bondiq.domain import (
    BondInstrument,
    CouponFrequency,
    DayCountConvention,
    ScheduleGenerationRule,
    StubType,
)
from bondiq.schedule import generate_coupon_schedule


def _make_bond(
    *,
    frequency: CouponFrequency,
    issue_date: date,
    maturity_date: date,
    rule: ScheduleGenerationRule,
    eom: bool = False,
) -> BondInstrument:
    return BondInstrument(
        bond_id=uuid4(),
        name="Regular Test Bond",
        currency="USD",
        face_value=Decimal("1000"),
        coupon_rate=Decimal("0.05"),
        coupon_frequency=frequency,
        issue_date=issue_date,
        maturity_date=maturity_date,
        day_count_convention=DayCountConvention.ACT_ACT_ICMA,
        schedule_generation_rule=rule,
        end_of_month_rule=eom,
    )


@pytest.mark.parametrize("rule", [ScheduleGenerationRule.FORWARD, ScheduleGenerationRule.BACKWARD])
def test_regular_annual_semiannual_quarterly_monthly(rule: ScheduleGenerationRule) -> None:
    cases = [
        (CouponFrequency.ANNUAL, date(2024, 1, 15), date(2027, 1, 15), 3),
        (CouponFrequency.SEMIANNUAL, date(2024, 1, 15), date(2026, 1, 15), 4),
        (CouponFrequency.QUARTERLY, date(2024, 1, 15), date(2025, 1, 15), 4),
        (CouponFrequency.MONTHLY, date(2024, 1, 15), date(2024, 7, 15), 6),
    ]
    for freq, issue, maturity, expected_count in cases:
        bond = _make_bond(frequency=freq, issue_date=issue, maturity_date=maturity, rule=rule)
        schedule = generate_coupon_schedule(bond)

        assert len(schedule.periods) == expected_count
        assert schedule.dates_unadjusted is True
        assert schedule.periods[0].accrual_start == issue
        assert schedule.periods[-1].accrual_end == maturity

        for idx, period in enumerate(schedule.periods, start=1):
            assert period.period_number == idx
            assert period.accrual_start < period.accrual_end
            assert period.is_stub is False
            assert period.stub_type == StubType.NONE
            assert len(period.reference_periods) == 1
            if idx > 1:
                assert period.accrual_start == schedule.periods[idx - 2].accrual_end
