"""Hypothesis property-based tests for day-count conventions."""

from datetime import date, timedelta
from decimal import Decimal

from hypothesis import given
from hypothesis import strategies as st

from bondiq.conventions import year_fraction
from bondiq.domain import CouponFrequency, DayCountConvention, ReferencePeriod

SIMPLE_CONVENTIONS = [
    DayCountConvention.ACT_360,
    DayCountConvention.ACT_365_FIXED,
    DayCountConvention.ACT_ACT_ISDA,
    DayCountConvention.THIRTY_360_US,
    DayCountConvention.THIRTY_E_360,
]

bounded_dates = st.dates(min_value=date(1990, 1, 1), max_value=date(2050, 12, 31))


@given(d=bounded_dates, convention=st.sampled_from(list(DayCountConvention)))
def test_identical_dates_always_zero(d: date, convention: DayCountConvention) -> None:
    """year_fraction(d, d, convention) == 0 for every supported convention."""
    ref = ReferencePeriod(d, d + timedelta(days=180), CouponFrequency.SEMIANNUAL)
    assert year_fraction(d, d, convention, reference_period=ref, maturity_date=d) == Decimal("0")


@given(
    start=bounded_dates,
    delta_days=st.integers(min_value=0, max_value=3650),
    convention=st.sampled_from(SIMPLE_CONVENTIONS),
)
def test_valid_intervals_produce_non_negative_year_fractions(
    start: date,
    delta_days: int,
    convention: DayCountConvention,
) -> None:
    end = start + timedelta(days=delta_days)
    yf = year_fraction(start, end, convention)
    assert yf >= Decimal("0")


@given(
    start=bounded_dates,
    delta_days=st.integers(min_value=0, max_value=3650),
)
def test_act_360_and_act_365_exact_ratio_invariant(start: date, delta_days: int) -> None:
    end = start + timedelta(days=delta_days)
    assert year_fraction(start, end, DayCountConvention.ACT_360) == (
        Decimal(delta_days) / Decimal(360)
    )
    assert year_fraction(start, end, DayCountConvention.ACT_365_FIXED) == (
        Decimal(delta_days) / Decimal(365)
    )
