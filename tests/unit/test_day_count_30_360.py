"""Unit tests for 30/360 US, 30E/360, and 30E/360 ISDA day-count conventions."""

from datetime import date
from decimal import Decimal

import pytest

from bondiq.conventions import year_fraction
from bondiq.domain import DayCountConvention, InvalidDateRangeError, MissingReferencePeriodError


def test_30_360_us_rules() -> None:
    # 31st start and end: 2024-01-31 to 2024-03-31 -> (30-30 + 2*30) / 360 = 60/360
    assert year_fraction(
        date(2024, 1, 31), date(2024, 3, 31), DayCountConvention.THIRTY_360_US
    ) == Decimal(60) / Decimal(360)

    # d1=30, d2=31 -> d2 becomes 30: 2024-04-30 to 2024-05-31 -> 30/360
    assert year_fraction(
        date(2024, 4, 30), date(2024, 5, 31), DayCountConvention.THIRTY_360_US
    ) == Decimal(30) / Decimal(360)

    # d1=29 (non-Feb), d2=31 -> d2 stays 31: 2024-01-29 to 2024-03-31 -> (60 + 2)/360 = 62/360
    assert year_fraction(
        date(2024, 1, 29), date(2024, 3, 31), DayCountConvention.THIRTY_360_US
    ) == Decimal(62) / Decimal(360)

    # Feb 28 (non-leap) to Feb 29 (leap): both EOM Feb -> d1=30, d2=30 -> 360/360 = 1
    assert year_fraction(
        date(2023, 2, 28), date(2024, 2, 29), DayCountConvention.THIRTY_360_US
    ) == Decimal("1")

    # Feb 29 (leap) to Mar 31: start EOM Feb -> d1=30, so d2=31 becomes 30 -> 30/360
    assert year_fraction(
        date(2024, 2, 29), date(2024, 3, 31), DayCountConvention.THIRTY_360_US
    ) == Decimal(30) / Decimal(360)

    # Feb 28 (non-leap) to Mar 15: d1=30 -> (30 + 15 - 30)/360 = 15/360
    assert year_fraction(
        date(2023, 2, 28), date(2023, 3, 15), DayCountConvention.THIRTY_360_US
    ) == Decimal(15) / Decimal(360)


def test_30e_360_rules() -> None:
    # d1=31 -> 30, d2=31 -> 30
    assert year_fraction(
        date(2024, 1, 29), date(2024, 3, 31), DayCountConvention.THIRTY_E_360
    ) == Decimal(61) / Decimal(360)  # differs from 30/360 US (62/360)!

    # Feb EOM is NOT adjusted in 30E/360
    assert year_fraction(
        date(2023, 2, 28), date(2023, 3, 31), DayCountConvention.THIRTY_E_360
    ) == Decimal(32) / Decimal(360)  # (30 + 30 - 28)/360 = 32/360


def test_30e_360_isda_feb_end_and_maturity_exception() -> None:
    # Without maturity_date when end_date is Feb EOM -> explicit rejection
    with pytest.raises(MissingReferencePeriodError, match="maturity_date"):
        year_fraction(date(2023, 8, 31), date(2024, 2, 29), DayCountConvention.THIRTY_E_360_ISDA)

    # Non-maturity Feb EOM -> d2 becomes 30: 2023-08-31 (d1=30) to 2024-02-29 (d2=30) -> 180/360
    assert year_fraction(
        date(2023, 8, 31),
        date(2024, 2, 29),
        DayCountConvention.THIRTY_E_360_ISDA,
        maturity_date=date(2025, 2, 28),
    ) == Decimal("0.5")

    # Maturity Feb EOM -> d2 stays 29: 2023-08-31 (d1=30) to 2024-02-29 (d2=29) -> 179/360
    assert year_fraction(
        date(2023, 8, 31),
        date(2024, 2, 29),
        DayCountConvention.THIRTY_E_360_ISDA,
        maturity_date=date(2024, 2, 29),
    ) == Decimal(179) / Decimal(360)


def test_30_360_reversed_dates_rejected() -> None:
    with pytest.raises(InvalidDateRangeError):
        year_fraction(date(2024, 3, 1), date(2024, 2, 1), DayCountConvention.THIRTY_360_US)
