"""Shared types and date helpers for day-count conventions."""

import calendar
from dataclasses import dataclass
from datetime import date

from bondiq.domain.exceptions import InvalidDateRangeError
from bondiq.domain.schedule import ReferencePeriod


@dataclass(frozen=True, slots=True)
class DayCountContext:
    """Optional contextual metadata required by specific day-count conventions."""

    reference_periods: tuple[ReferencePeriod, ...] | None = None
    maturity_date: date | None = None


def validate_date_range(start_date: date, end_date: date) -> None:
    """Validate that start_date <= end_date."""
    if end_date < start_date:
        raise InvalidDateRangeError(
            f"end_date ({end_date}) cannot precede start_date ({start_date})"
        )


def is_leap_year(year: int) -> bool:
    """Return True if the Gregorian calendar year is a leap year."""
    return calendar.isleap(year)


def is_end_of_february(d: date) -> bool:
    """Return True if d is the last calendar day of February (28th or 29th)."""
    if d.month != 2:
        return False
    return d.day == (29 if is_leap_year(d.year) else 28)
