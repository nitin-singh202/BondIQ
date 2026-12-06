"""Stub classification helpers for coupon schedule generation."""

from datetime import date

from bondiq.domain.enums import CouponFrequency, StubType
from bondiq.schedule.date_utils import add_months, is_last_day_of_month


def classify_first_stub(
    issue_date: date,
    first_coupon_date: date,
    frequency: CouponFrequency,
    *,
    end_of_month_rule: bool,
) -> StubType:
    """Classify the initial period [issue_date, first_coupon_date) as NONE, SHORT, or LONG."""
    eom = end_of_month_rule and is_last_day_of_month(first_coupon_date)
    regular_start = add_months(first_coupon_date, -frequency.months_per_period, end_of_month=eom)
    if regular_start == issue_date:
        return StubType.NONE
    if issue_date > regular_start:
        return StubType.SHORT_FIRST
    return StubType.LONG_FIRST


def classify_final_stub(
    last_coupon_date: date,
    maturity_date: date,
    frequency: CouponFrequency,
    *,
    end_of_month_rule: bool,
) -> StubType:
    """Classify the final period [last_coupon_date, maturity_date) as NONE, SHORT, or LONG."""
    eom = end_of_month_rule and is_last_day_of_month(last_coupon_date)
    regular_end = add_months(last_coupon_date, frequency.months_per_period, end_of_month=eom)
    if regular_end == maturity_date:
        return StubType.NONE
    if maturity_date < regular_end:
        return StubType.SHORT_FINAL
    return StubType.LONG_FINAL
