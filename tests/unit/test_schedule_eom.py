"""Unit tests for End-of-Month (EOM) schedule generation rules."""

from datetime import date
from decimal import Decimal
from uuid import uuid4

from bondiq.domain import (
    BondInstrument,
    CouponFrequency,
    DayCountConvention,
    ScheduleGenerationRule,
)
from bondiq.schedule import generate_coupon_schedule


def test_eom_enabled_preserves_month_end_from_feb_28_and_29() -> None:
    # Feb 28 (non-leap) -> Aug 31 -> Feb 29 (leap) -> Aug 31
    bond = BondInstrument(
        bond_id=uuid4(),
        name="EOM Enabled Bond",
        currency="USD",
        face_value=Decimal("1000"),
        coupon_rate=Decimal("0.05"),
        coupon_frequency=CouponFrequency.SEMIANNUAL,
        issue_date=date(2023, 2, 28),
        maturity_date=date(2024, 8, 31),
        day_count_convention=DayCountConvention.ACT_ACT_ICMA,
        schedule_generation_rule=ScheduleGenerationRule.FORWARD,
        end_of_month_rule=True,
    )
    schedule = generate_coupon_schedule(bond)
    ends = [p.accrual_end for p in schedule.periods]
    assert ends == [date(2023, 8, 31), date(2024, 2, 29), date(2024, 8, 31)]


def test_eom_disabled_clamps_without_drift_from_jan_31() -> None:
    # Jan 31 -> Feb 29 (leap) -> Mar 31 -> Apr 30 -> May 31
    bond = BondInstrument(
        bond_id=uuid4(),
        name="EOM Disabled Monthly",
        currency="USD",
        face_value=Decimal("1000"),
        coupon_rate=Decimal("0.05"),
        coupon_frequency=CouponFrequency.MONTHLY,
        issue_date=date(2024, 1, 31),
        maturity_date=date(2024, 5, 31),
        day_count_convention=DayCountConvention.ACT_365_FIXED,
        schedule_generation_rule=ScheduleGenerationRule.FORWARD,
        end_of_month_rule=False,
    )
    schedule = generate_coupon_schedule(bond)
    ends = [p.accrual_end for p in schedule.periods]
    assert ends == [
        date(2024, 2, 29),
        date(2024, 3, 31),
        date(2024, 4, 30),
        date(2024, 5, 31),
    ]
