"""Deterministic date arithmetic utilities for coupon schedule generation."""

import calendar
from datetime import date


def days_in_month(year: int, month: int) -> int:
    """Return the number of calendar days in the given year and month."""
    return calendar.monthrange(year, month)[1]


def is_last_day_of_month(d: date) -> bool:
    """Return True if d is the final calendar day of its month."""
    return d.day == days_in_month(d.year, d.month)


def add_months(
    anchor: date,
    months: int,
    *,
    end_of_month: bool = False,
) -> date:
    """Shift an anchor date by an integer number of months without day-drift.

    When end_of_month is True and anchor is the last calendar day of its month,
    the resulting date is snapped to the last calendar day of the target month.
    Otherwise, the anchor's day is preserved and clamped only when the target
    month has fewer days.
    """
    total_months = (anchor.year * 12) + (anchor.month - 1) + months
    target_year, zero_based_month = divmod(total_months, 12)
    target_month = zero_based_month + 1
    max_day = days_in_month(target_year, target_month)

    if end_of_month and is_last_day_of_month(anchor):
        target_day = max_day
    else:
        target_day = min(anchor.day, max_day)

    return date(target_year, target_month, target_day)
