"""ICMA reference-period construction for regular and stub coupon periods."""

from datetime import date

from bondiq.domain.enums import CouponFrequency, StubType
from bondiq.domain.exceptions import ScheduleGenerationError
from bondiq.domain.schedule import ReferencePeriod
from bondiq.schedule.date_utils import add_months, is_last_day_of_month


def build_reference_periods(
    accrual_start: date,
    accrual_end: date,
    frequency: CouponFrequency,
    stub_type: StubType,
    *,
    end_of_month_rule: bool,
) -> tuple[ReferencePeriod, ...]:
    """Construct ICMA reference periods for a coupon accrual period."""
    step = frequency.months_per_period

    if stub_type == StubType.NONE:
        return (ReferencePeriod(accrual_start, accrual_end, frequency),)

    if stub_type == StubType.SHORT_FIRST:
        eom = end_of_month_rule and is_last_day_of_month(accrual_end)
        notional_start = add_months(accrual_end, -step, end_of_month=eom)
        if notional_start > accrual_start:
            raise ScheduleGenerationError(
                f"SHORT_FIRST period [{accrual_start}, {accrual_end}) exceeds one regular period"
            )
        return (ReferencePeriod(notional_start, accrual_end, frequency),)

    if stub_type == StubType.SHORT_FINAL:
        eom = end_of_month_rule and is_last_day_of_month(accrual_start)
        notional_end = add_months(accrual_start, step, end_of_month=eom)
        if notional_end < accrual_end:
            raise ScheduleGenerationError(
                f"SHORT_FINAL period [{accrual_start}, {accrual_end}) exceeds one regular period"
            )
        return (ReferencePeriod(accrual_start, notional_end, frequency),)

    if stub_type == StubType.LONG_FIRST:
        eom = end_of_month_rule and is_last_day_of_month(accrual_end)
        refs: list[ReferencePeriod] = []
        cursor = accrual_end
        k = 1
        while cursor > accrual_start:
            prev_date = add_months(accrual_end, -k * step, end_of_month=eom)
            refs.append(ReferencePeriod(prev_date, cursor, frequency))
            cursor = prev_date
            k += 1
            if k > 24:
                raise ScheduleGenerationError("LONG_FIRST stub exceeds maximum decomposition depth")
        refs.reverse()
        return tuple(refs)

    if stub_type == StubType.LONG_FINAL:
        eom = end_of_month_rule and is_last_day_of_month(accrual_start)
        refs = []
        cursor = accrual_start
        k = 1
        while cursor < accrual_end:
            next_date = add_months(accrual_start, k * step, end_of_month=eom)
            refs.append(ReferencePeriod(cursor, next_date, frequency))
            cursor = next_date
            k += 1
            if k > 24:
                raise ScheduleGenerationError("LONG_FINAL stub exceeds maximum decomposition depth")
        return tuple(refs)

    raise ScheduleGenerationError(f"Unsupported stub_type for reference periods: {stub_type}")
