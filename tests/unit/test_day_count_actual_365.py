"""Unit tests for ACT/365 Fixed day-count convention."""

from datetime import date
from decimal import Decimal

import pytest

from bondiq.conventions import year_fraction
from bondiq.domain import DayCountConvention, InvalidDateRangeError


def test_act_365_identical_dates_returns_zero() -> None:
    assert year_fraction(
        date(2024, 6, 1), date(2024, 6, 1), DayCountConvention.ACT_365_FIXED
    ) == Decimal("0")


def test_act_365_reversed_dates_raises() -> None:
    with pytest.raises(InvalidDateRangeError):
        year_fraction(date(2024, 6, 2), date(2024, 6, 1), DayCountConvention.ACT_365_FIXED)


@pytest.mark.parametrize(
    "start_date,end_date,expected",
    [
        (date(2023, 1, 1), date(2024, 1, 1), Decimal("1")),  # 365 / 365
        (date(2024, 1, 1), date(2025, 1, 1), Decimal(366) / Decimal(365)),  # Leap year keeps 365
        (date(2024, 2, 28), date(2024, 2, 29), Decimal(1) / Decimal(365)),
        (date(2023, 12, 15), date(2024, 1, 15), Decimal(31) / Decimal(365)),
    ],
)
def test_act_365_fixed_intervals(start_date: date, end_date: date, expected: Decimal) -> None:
    result = year_fraction(start_date, end_date, DayCountConvention.ACT_365_FIXED)
    assert result == expected
