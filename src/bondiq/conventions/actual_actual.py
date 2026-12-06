"""ACT/ACT ISDA and ACT/ACT ICMA day-count conventions."""

from datetime import date
from decimal import Decimal

from bondiq.conventions.base import DayCountContext, is_leap_year, validate_date_range
from bondiq.domain.exceptions import MissingReferencePeriodError


def year_fraction_act_act_isda(
    start_date: date,
    end_date: date,
    context: DayCountContext | None = None,
) -> Decimal:
    """Calculate year fraction under ACT/ACT ISDA.

    Splits the interval [start_date, end_date) at calendar-year boundaries and divides
    each segment's actual days by 366 (leap year) or 365 (non-leap year).
    """
    validate_date_range(start_date, end_date)
    if start_date == end_date:
        return Decimal("0")

    if start_date.year == end_date.year:
        denom = 366 if is_leap_year(start_date.year) else 365
        return Decimal((end_date - start_date).days) / Decimal(denom)

    total = Decimal("0")

    first_year_end = date(start_date.year + 1, 1, 1)
    first_denom = 366 if is_leap_year(start_date.year) else 365
    total += Decimal((first_year_end - start_date).days) / Decimal(first_denom)

    full_years = end_date.year - start_date.year - 1
    if full_years > 0:
        total += Decimal(full_years)

    last_year_start = date(end_date.year, 1, 1)
    last_denom = 366 if is_leap_year(end_date.year) else 365
    total += Decimal((end_date - last_year_start).days) / Decimal(last_denom)

    return total


def year_fraction_act_act_icma(
    start_date: date,
    end_date: date,
    context: DayCountContext | None = None,
) -> Decimal:
    """Calculate year fraction under ACT/ACT ICMA.

    Formula for each reference period segment:
        overlap_days / (actual_days_in_reference_period * payments_per_year)
    """
    validate_date_range(start_date, end_date)
    if context is None or not context.reference_periods:
        raise MissingReferencePeriodError(
            "ACT/ACT ICMA requires explicit reference_periods in context"
        )

    if start_date == end_date:
        return Decimal("0")

    total_days = (end_date - start_date).days
    covered_days = 0
    total_fraction = Decimal("0")
    sorted_refs = sorted(context.reference_periods, key=lambda r: (r.start_date, r.end_date))
    prev_end: date | None = None

    for ref in sorted_refs:
        if ref.end_date <= ref.start_date:
            raise MissingReferencePeriodError(
                f"Invalid reference period [{ref.start_date}, {ref.end_date})"
            )
        if prev_end is not None and ref.start_date < prev_end:
            raise MissingReferencePeriodError(
                f"Overlapping reference periods detected at {ref.start_date} < {prev_end}"
            )
        prev_end = ref.end_date

        overlap_start = max(start_date, ref.start_date)
        overlap_end = min(end_date, ref.end_date)
        if overlap_end <= overlap_start:
            continue

        overlap_days = (overlap_end - overlap_start).days
        ref_days = (ref.end_date - ref.start_date).days
        denom = Decimal(ref_days * ref.frequency.payments_per_year)
        total_fraction += Decimal(overlap_days) / denom
        covered_days += overlap_days

    if covered_days != total_days:
        raise MissingReferencePeriodError(
            f"Reference periods cover {covered_days} of {total_days} days "
            f"for [{start_date}, {end_date})"
        )

    return total_fraction
