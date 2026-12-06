"""Adversarial and boundary tests for dates, leap years, conventions, and stubs."""

from datetime import date
from decimal import Decimal
from uuid import uuid4

import pytest

from bondiq.conventions import get_convention_spec, year_fraction
from bondiq.domain import (
    BondInstrument,
    CouponFrequency,
    DayCountConvention,
    InvalidDateRangeError,
    MissingReferencePeriodError,
    ScheduleGenerationError,
    ScheduleGenerationRule,
    StubPolicy,
    UnsupportedConventionError,
)
from bondiq.schedule import generate_coupon_schedule


def test_unsupported_convention_rejected() -> None:
    with pytest.raises(UnsupportedConventionError):
        get_convention_spec("ACT/999")  # type: ignore[arg-type]
    with pytest.raises(UnsupportedConventionError):
        year_fraction(date(2024, 1, 1), date(2024, 2, 1), "30/360_BAD")  # type: ignore[arg-type]


def test_reversed_dates_rejected_for_all_conventions() -> None:
    for conv in DayCountConvention:
        with pytest.raises(InvalidDateRangeError):
            year_fraction(date(2024, 5, 2), date(2024, 5, 1), conv)


def test_century_non_leap_year_1900_and_leap_year_2000() -> None:
    # 1900 was NOT a leap year; 2000 WAS a leap year
    assert year_fraction(
        date(1900, 1, 1), date(1901, 1, 1), DayCountConvention.ACT_ACT_ISDA
    ) == Decimal("1")
    assert year_fraction(
        date(1900, 1, 1), date(1901, 1, 1), DayCountConvention.ACT_365_FIXED
    ) == Decimal("1")  # 365 / 365
    assert year_fraction(
        date(2000, 1, 1), date(2001, 1, 1), DayCountConvention.ACT_365_FIXED
    ) == Decimal(366) / Decimal(365)


def test_long_stub_rejected_when_total_life_shorter_than_one_period() -> None:
    bond = BondInstrument(
        bond_id=uuid4(),
        name="Too Short For Long Stub",
        currency="USD",
        face_value=Decimal("1000"),
        coupon_rate=Decimal("0.05"),
        coupon_frequency=CouponFrequency.SEMIANNUAL,
        issue_date=date(2024, 1, 15),
        maturity_date=date(2024, 4, 15),
        day_count_convention=DayCountConvention.ACT_ACT_ICMA,
        schedule_generation_rule=ScheduleGenerationRule.BACKWARD,
        stub_policy=StubPolicy.LONG,
    )
    with pytest.raises(ScheduleGenerationError, match="less than one regular period"):
        generate_coupon_schedule(bond)


def test_missing_icma_and_30e_isda_context_rejected() -> None:
    with pytest.raises(MissingReferencePeriodError):
        year_fraction(date(2024, 1, 15), date(2024, 7, 15), DayCountConvention.ACT_ACT_ICMA)
    with pytest.raises(MissingReferencePeriodError):
        year_fraction(date(2023, 8, 31), date(2024, 2, 29), DayCountConvention.THIRTY_E_360_ISDA)
