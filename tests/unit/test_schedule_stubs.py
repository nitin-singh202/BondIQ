"""Unit tests for short and long stub coupon schedule generation."""

from datetime import date
from decimal import Decimal
from uuid import uuid4

import pytest

from bondiq.domain import (
    BondInstrument,
    CouponFrequency,
    DayCountConvention,
    ScheduleGenerationError,
    ScheduleGenerationRule,
    StubPolicy,
    StubType,
)
from bondiq.schedule import generate_coupon_schedule


def test_backward_short_first_stub() -> None:
    bond = BondInstrument(
        bond_id=uuid4(),
        name="Short First Bond",
        currency="USD",
        face_value=Decimal("1000"),
        coupon_rate=Decimal("0.04"),
        coupon_frequency=CouponFrequency.SEMIANNUAL,
        issue_date=date(2024, 3, 15),
        maturity_date=date(2025, 7, 15),
        day_count_convention=DayCountConvention.ACT_ACT_ICMA,
        schedule_generation_rule=ScheduleGenerationRule.BACKWARD,
        stub_policy=StubPolicy.SHORT,
    )
    schedule = generate_coupon_schedule(bond)

    assert len(schedule.periods) == 3
    first = schedule.periods[0]
    assert first.accrual_start == date(2024, 3, 15)
    assert first.accrual_end == date(2024, 7, 15)
    assert first.is_stub is True
    assert first.stub_type == StubType.SHORT_FIRST
    assert first.reference_periods[0].start_date == date(2024, 1, 15)
    assert first.reference_periods[0].end_date == date(2024, 7, 15)


def test_backward_long_first_stub() -> None:
    bond = BondInstrument(
        bond_id=uuid4(),
        name="Long First Bond",
        currency="USD",
        face_value=Decimal("1000"),
        coupon_rate=Decimal("0.04"),
        coupon_frequency=CouponFrequency.SEMIANNUAL,
        issue_date=date(2023, 11, 15),
        maturity_date=date(2025, 7, 15),
        day_count_convention=DayCountConvention.ACT_ACT_ICMA,
        schedule_generation_rule=ScheduleGenerationRule.BACKWARD,
        stub_policy=StubPolicy.LONG,
    )
    schedule = generate_coupon_schedule(bond)

    assert len(schedule.periods) == 3
    first = schedule.periods[0]
    assert first.accrual_start == date(2023, 11, 15)
    assert first.accrual_end == date(2024, 7, 15)
    assert first.is_stub is True
    assert first.stub_type == StubType.LONG_FIRST
    assert len(first.reference_periods) == 2
    assert first.reference_periods[0].start_date == date(2023, 7, 15)
    assert first.reference_periods[0].end_date == date(2024, 1, 15)
    assert first.reference_periods[1].start_date == date(2024, 1, 15)
    assert first.reference_periods[1].end_date == date(2024, 7, 15)


def test_forward_short_final_and_long_final_stubs() -> None:
    short_bond = BondInstrument(
        bond_id=uuid4(),
        name="Short Final Bond",
        currency="USD",
        face_value=Decimal("1000"),
        coupon_rate=Decimal("0.04"),
        coupon_frequency=CouponFrequency.SEMIANNUAL,
        issue_date=date(2024, 1, 15),
        maturity_date=date(2025, 4, 15),
        day_count_convention=DayCountConvention.ACT_ACT_ICMA,
        schedule_generation_rule=ScheduleGenerationRule.FORWARD,
        stub_policy=StubPolicy.SHORT,
    )
    short_sched = generate_coupon_schedule(short_bond)
    assert len(short_sched.periods) == 3
    assert short_sched.periods[-1].stub_type == StubType.SHORT_FINAL
    assert short_sched.periods[-1].accrual_start == date(2025, 1, 15)
    assert short_sched.periods[-1].accrual_end == date(2025, 4, 15)
    assert short_sched.periods[-1].reference_periods[0].end_date == date(2025, 7, 15)

    long_bond = BondInstrument(
        bond_id=uuid4(),
        name="Long Final Bond",
        currency="USD",
        face_value=Decimal("1000"),
        coupon_rate=Decimal("0.04"),
        coupon_frequency=CouponFrequency.SEMIANNUAL,
        issue_date=date(2024, 1, 15),
        maturity_date=date(2025, 4, 15),
        day_count_convention=DayCountConvention.ACT_ACT_ICMA,
        schedule_generation_rule=ScheduleGenerationRule.FORWARD,
        stub_policy=StubPolicy.LONG,
    )
    long_sched = generate_coupon_schedule(long_bond)
    assert len(long_sched.periods) == 2
    assert long_sched.periods[-1].stub_type == StubType.LONG_FINAL
    assert long_sched.periods[-1].accrual_start == date(2024, 7, 15)
    assert long_sched.periods[-1].accrual_end == date(2025, 4, 15)
    assert len(long_sched.periods[-1].reference_periods) == 2


def test_explicit_first_and_last_coupon_dates() -> None:
    # Explicit first_coupon_date under BACKWARD
    bond_first = BondInstrument(
        bond_id=uuid4(),
        name="Explicit First Coupon",
        currency="USD",
        face_value=Decimal("1000"),
        coupon_rate=Decimal("0.05"),
        coupon_frequency=CouponFrequency.SEMIANNUAL,
        issue_date=date(2024, 2, 1),
        first_coupon_date=date(2024, 7, 15),
        maturity_date=date(2025, 7, 15),
        day_count_convention=DayCountConvention.ACT_ACT_ICMA,
        schedule_generation_rule=ScheduleGenerationRule.BACKWARD,
    )
    sched_first = generate_coupon_schedule(bond_first)
    assert sched_first.periods[0].stub_type == StubType.SHORT_FIRST
    assert sched_first.periods[0].accrual_end == date(2024, 7, 15)

    # Explicit misaligned first_coupon_date under BACKWARD is rejected
    bad_bond = BondInstrument(
        bond_id=uuid4(),
        name="Misaligned First Coupon",
        currency="USD",
        face_value=Decimal("1000"),
        coupon_rate=Decimal("0.05"),
        coupon_frequency=CouponFrequency.SEMIANNUAL,
        issue_date=date(2024, 2, 1),
        first_coupon_date=date(2024, 6, 1),
        maturity_date=date(2025, 7, 15),
        day_count_convention=DayCountConvention.ACT_ACT_ICMA,
        schedule_generation_rule=ScheduleGenerationRule.BACKWARD,
    )
    with pytest.raises(ScheduleGenerationError, match="not aligned"):
        generate_coupon_schedule(bad_bond)
