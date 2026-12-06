"""ACT/365 Fixed day-count convention."""

from datetime import date
from decimal import Decimal

from bondiq.conventions.base import DayCountContext, validate_date_range


def year_fraction_act_365_fixed(
    start_date: date,
    end_date: date,
    context: DayCountContext | None = None,
) -> Decimal:
    """Calculate year fraction under ACT/365 Fixed: ActualDays / 365."""
    validate_date_range(start_date, end_date)
    if start_date == end_date:
        return Decimal("0")
    actual_days = (end_date - start_date).days
    return Decimal(actual_days) / Decimal(365)
