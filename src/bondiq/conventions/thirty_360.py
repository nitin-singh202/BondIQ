"""30/360 US (NASD), 30E/360, and 30E/360 ISDA day-count conventions."""

from datetime import date
from decimal import Decimal

from bondiq.conventions.base import DayCountContext, is_end_of_february, validate_date_range
from bondiq.domain.exceptions import MissingReferencePeriodError


def _thirty_360_formula(
    y1: int, m1: int, d1: int, y2: int, m2: int, d2: int
) -> Decimal:
    numerator = (y2 - y1) * 360 + (m2 - m1) * 30 + (d2 - d1)
    return Decimal(numerator) / Decimal(360)


def year_fraction_30_360_us(
    start_date: date,
    end_date: date,
    context: DayCountContext | None = None,
) -> Decimal:
    """Calculate year fraction under 30/360 US (NASD / Bond Basis).

    Rules:
    1. If start_date and end_date are both the last day of February, set d2 = 30.
    2. If start_date is the last day of February, set d1 = 30.
    3. If d2 == 31 and d1 in (30, 31), set d2 = 30.
    4. If d1 == 31, set d1 = 30.
    """
    validate_date_range(start_date, end_date)
    if start_date == end_date:
        return Decimal("0")

    d1, d2 = start_date.day, end_date.day
    start_eom_feb = is_end_of_february(start_date)
    end_eom_feb = is_end_of_february(end_date)

    if start_eom_feb and end_eom_feb:
        d2 = 30
    if start_eom_feb:
        d1 = 30
    if d2 == 31 and d1 in (30, 31):
        d2 = 30
    if d1 == 31:
        d1 = 30

    return _thirty_360_formula(
        start_date.year, start_date.month, d1, end_date.year, end_date.month, d2
    )


def year_fraction_30e_360(
    start_date: date,
    end_date: date,
    context: DayCountContext | None = None,
) -> Decimal:
    """Calculate year fraction under European 30E/360.

    Rules:
    1. If d1 == 31, set d1 = 30.
    2. If d2 == 31, set d2 = 30.
    February month-end dates are not adjusted to 30.
    """
    validate_date_range(start_date, end_date)
    if start_date == end_date:
        return Decimal("0")

    d1 = 30 if start_date.day == 31 else start_date.day
    d2 = 30 if end_date.day == 31 else end_date.day

    return _thirty_360_formula(
        start_date.year, start_date.month, d1, end_date.year, end_date.month, d2
    )


def year_fraction_30e_360_isda(
    start_date: date,
    end_date: date,
    context: DayCountContext | None = None,
) -> Decimal:
    """Calculate year fraction under 30E/360 ISDA.

    Rules:
    1. If d1 == 31 or start_date is the last day of February, set d1 = 30.
    2. If d2 == 31 or (end_date is the last day of February and end_date != maturity_date),
       set d2 = 30.
    """
    validate_date_range(start_date, end_date)
    if start_date == end_date:
        return Decimal("0")

    end_eom_feb = is_end_of_february(end_date)
    if end_eom_feb and (context is None or context.maturity_date is None):
        raise MissingReferencePeriodError(
            "30E/360 ISDA requires maturity_date in context when end_date is end of February"
        )

    d1 = 30 if (start_date.day == 31 or is_end_of_february(start_date)) else start_date.day
    if end_eom_feb:
        assert context is not None and context.maturity_date is not None
        d2 = end_date.day if end_date == context.maturity_date else 30
    else:
        d2 = 30 if end_date.day == 31 else end_date.day

    return _thirty_360_formula(
        start_date.year, start_date.month, d1, end_date.year, end_date.month, d2
    )
