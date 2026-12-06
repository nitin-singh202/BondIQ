"""Unit tests for ACT/360 day-count convention."""

from datetime import date
from decimal import Decimal

import pytest

from bondiq.conventions import year_fraction
from bondiq.domain import DayCountConvention, InvalidDateRangeError


def test_act_360_identical_dates_returns_zero() -> None:
    assert year_fraction(date(2024, 3, 15), date(2024, 3, 15), DayCountConvention.ACT_360) == (
        Decimal("0")
    )


def test_act_360_reversed_dates_raises() -> None:
    with pytest.raises(InvalidDateRangeError):
        year_fraction(date(2024, 3, 15), date(2024, 3, 14), DayCountConvention.ACT_360)


@pytest.mark.parametrize(
    "start_date,end_date,expected",
    [
        (date(2024, 1, 1), date(2024, 1, 2), Decimal(1) / Decimal(360)),
        (date(2024, 1, 1), date(2024, 3, 31), Decimal("0.25")),  # 90 days (leap year)
        (date(2023, 1, 1), date(2023, 4, 1), Decimal("0.25")),  # 90 days (non-leap)
        (date(2024, 2, 28), date(2024, 2, 29), Decimal(1) / Decimal(360)),
        (date(2023, 12, 15), date(2024, 1, 15), Decimal(31) / Decimal(360)),
        (date(2024, 1, 1), date(2025, 1, 1), Decimal(366) / Decimal(360)),
    ],
)
def test_act_360_intervals(start_date: date, end_date: date, expected: Decimal) -> None:
    result = year_fraction(start_date, end_date, DayCountConvention.ACT_360)
    assert result == expected
