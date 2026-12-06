"""Unit tests for ACT/ACT ISDA and ACT/ACT ICMA day-count conventions."""

from datetime import date
from decimal import Decimal

import pytest

from bondiq.conventions import year_fraction
from bondiq.domain import (
    CouponFrequency,
    DayCountConvention,
    InvalidDateRangeError,
    MissingReferencePeriodError,
    ReferencePeriod,
)


def test_act_act_isda_within_leap_and_non_leap_years() -> None:
    assert year_fraction(
        date(2023, 1, 1), date(2024, 1, 1), DayCountConvention.ACT_ACT_ISDA
    ) == Decimal("1")
    assert year_fraction(
        date(2024, 1, 1), date(2025, 1, 1), DayCountConvention.ACT_ACT_ISDA
    ) == Decimal("1")
    assert year_fraction(
        date(2024, 1, 1), date(2024, 7, 1), DayCountConvention.ACT_ACT_ISDA
    ) == Decimal(182) / Decimal(366)


def test_act_act_isda_cross_year_leap_to_non_leap() -> None:
    # 2024-07-01 to 2025-07-01: 184 days in 2024 (leap: /366) + 181 days in 2025 (non-leap: /365)
    expected = (Decimal(184) / Decimal(366)) + (Decimal(181) / Decimal(365))
    result = year_fraction(date(2024, 7, 1), date(2025, 7, 1), DayCountConvention.ACT_ACT_ISDA)
    assert result == expected


def test_act_act_isda_multi_year_span() -> None:
    # 2023-07-01 to 2025-07-01: 184/365 (2023) + 1 (full 2024) + 181/365 (2025) = 2
    expected = (Decimal(184) / Decimal(365)) + Decimal(1) + (Decimal(181) / Decimal(365))
    result = year_fraction(date(2023, 7, 1), date(2025, 7, 1), DayCountConvention.ACT_ACT_ISDA)
    assert result == expected


def test_act_act_icma_requires_reference_period() -> None:
    with pytest.raises(MissingReferencePeriodError):
        year_fraction(date(2024, 1, 15), date(2024, 7, 15), DayCountConvention.ACT_ACT_ICMA)


def test_act_act_icma_regular_periods() -> None:
    # Semiannual regular period
    ref_semi = ReferencePeriod(date(2024, 1, 15), date(2024, 7, 15), CouponFrequency.SEMIANNUAL)
    assert year_fraction(
        date(2024, 1, 15),
        date(2024, 7, 15),
        DayCountConvention.ACT_ACT_ICMA,
        reference_period=ref_semi,
    ) == Decimal("0.5")

    # Annual regular period
    ref_ann = ReferencePeriod(date(2024, 1, 15), date(2025, 1, 15), CouponFrequency.ANNUAL)
    assert year_fraction(
        date(2024, 1, 15),
        date(2025, 1, 15),
        DayCountConvention.ACT_ACT_ICMA,
        reference_period=ref_ann,
    ) == Decimal("1")

    # Quarterly regular period
    ref_q = ReferencePeriod(date(2024, 1, 15), date(2024, 4, 15), CouponFrequency.QUARTERLY)
    assert year_fraction(
        date(2024, 1, 15),
        date(2024, 4, 15),
        DayCountConvention.ACT_ACT_ICMA,
        reference_period=ref_q,
    ) == Decimal("0.25")


def test_act_act_icma_short_and_long_stubs() -> None:
    # Short first stub: 2024-03-15 to 2024-07-15 inside notional [2024-01-15, 2024-07-15)
    short_ref = ReferencePeriod(date(2024, 1, 15), date(2024, 7, 15), CouponFrequency.SEMIANNUAL)
    actual_days = (date(2024, 7, 15) - date(2024, 3, 15)).days  # 122
    ref_days = (date(2024, 7, 15) - date(2024, 1, 15)).days  # 182
    assert year_fraction(
        date(2024, 3, 15),
        date(2024, 7, 15),
        DayCountConvention.ACT_ACT_ICMA,
        reference_period=short_ref,
    ) == Decimal(actual_days) / Decimal(ref_days * 2)

    # Long first stub: 2023-11-15 to 2024-07-15 decomposed into:
    # ref1 = [2023-07-15, 2024-01-15) (184 days, overlap 61 days)
    # ref2 = [2024-01-15, 2024-07-15) (182 days, overlap 182 days)
    ref1 = ReferencePeriod(date(2023, 7, 15), date(2024, 1, 15), CouponFrequency.SEMIANNUAL)
    ref2 = ReferencePeriod(date(2024, 1, 15), date(2024, 7, 15), CouponFrequency.SEMIANNUAL)
    expected_long = (Decimal(61) / Decimal(184 * 2)) + (Decimal(182) / Decimal(182 * 2))
    assert year_fraction(
        date(2023, 11, 15),
        date(2024, 7, 15),
        DayCountConvention.ACT_ACT_ICMA,
        reference_period=(ref1, ref2),
    ) == expected_long


def test_act_act_icma_rejects_gapped_reference_periods() -> None:
    ref = ReferencePeriod(date(2024, 2, 1), date(2024, 7, 15), CouponFrequency.SEMIANNUAL)
    with pytest.raises(MissingReferencePeriodError, match="Reference periods cover"):
        year_fraction(
            date(2024, 1, 15),
            date(2024, 7, 15),
            DayCountConvention.ACT_ACT_ICMA,
            reference_period=ref,
        )


def test_act_act_icma_rejects_overlapping_reference_periods() -> None:
    # Even if overlap days equal uncovered gap days, overlapping refs must be rejected
    ref1 = ReferencePeriod(date(2024, 1, 15), date(2024, 4, 15), CouponFrequency.SEMIANNUAL)
    ref2 = ReferencePeriod(date(2024, 3, 15), date(2024, 6, 14), CouponFrequency.SEMIANNUAL)
    with pytest.raises(MissingReferencePeriodError, match="Overlapping reference periods"):
        year_fraction(
            date(2024, 1, 15),
            date(2024, 7, 15),
            DayCountConvention.ACT_ACT_ICMA,
            reference_period=(ref1, ref2),
        )


def test_act_act_reversed_dates_rejected() -> None:
    with pytest.raises(InvalidDateRangeError):
        year_fraction(date(2024, 5, 1), date(2024, 4, 1), DayCountConvention.ACT_ACT_ISDA)
