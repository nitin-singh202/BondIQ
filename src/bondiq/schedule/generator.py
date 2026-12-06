"""Deterministic contractual coupon schedule generator."""

from datetime import date

from bondiq.domain.bond import BondInstrument
from bondiq.domain.enums import ScheduleGenerationRule, StubPolicy, StubType
from bondiq.domain.exceptions import ScheduleGenerationError
from bondiq.domain.schedule import CouponPeriod, CouponSchedule
from bondiq.schedule.date_utils import add_months, is_last_day_of_month
from bondiq.schedule.reference_periods import build_reference_periods
from bondiq.schedule.stubs import classify_final_stub, classify_first_stub


def _generate_forward_dates(bond: BondInstrument) -> tuple[list[date], StubType, StubType]:
    step = bond.coupon_frequency.months_per_period
    eom = bond.end_of_month_rule

    if bond.first_coupon_date is not None:
        anchor = bond.first_coupon_date
        dates = [bond.issue_date, anchor]
        eom_active = eom and is_last_day_of_month(anchor)
        k = 1
        while True:
            nxt = add_months(anchor, k * step, end_of_month=eom_active)
            if nxt > bond.maturity_date:
                raise ScheduleGenerationError(
                    f"FORWARD schedule from first_coupon_date ({anchor}) does not land on "
                    f"maturity_date ({bond.maturity_date})"
                )
            dates.append(nxt)
            if nxt == bond.maturity_date:
                break
            k += 1
        first_stub = classify_first_stub(
            bond.issue_date, anchor, bond.coupon_frequency, end_of_month_rule=eom
        )
        return dates, first_stub, StubType.NONE

    if bond.last_coupon_date is not None:
        anchor = bond.issue_date
        dates = [anchor]
        eom_active = eom and is_last_day_of_month(anchor)
        k = 1
        while True:
            nxt = add_months(anchor, k * step, end_of_month=eom_active)
            if nxt > bond.last_coupon_date:
                raise ScheduleGenerationError(
                    f"last_coupon_date ({bond.last_coupon_date}) is not aligned with "
                    f"FORWARD schedule from issue_date ({anchor})"
                )
            dates.append(nxt)
            if nxt == bond.last_coupon_date:
                break
            k += 1
        dates.append(bond.maturity_date)
        final_stub = classify_final_stub(
            bond.last_coupon_date,
            bond.maturity_date,
            bond.coupon_frequency,
            end_of_month_rule=eom,
        )
        return dates, StubType.NONE, final_stub

    anchor = bond.issue_date
    dates = [anchor]
    eom_active = eom and is_last_day_of_month(anchor)
    k = 1
    while True:
        nxt = add_months(anchor, k * step, end_of_month=eom_active)
        if nxt >= bond.maturity_date:
            if nxt == bond.maturity_date:
                dates.append(bond.maturity_date)
                return dates, StubType.NONE, StubType.NONE
            break
        dates.append(nxt)
        k += 1

    if bond.stub_policy == StubPolicy.LONG:
        if len(dates) < 2:
            raise ScheduleGenerationError(
                "Cannot form LONG_FINAL stub when bond duration is less than one regular period"
            )
        dates.pop()
        dates.append(bond.maturity_date)
        return dates, StubType.NONE, StubType.LONG_FINAL

    dates.append(bond.maturity_date)
    return dates, StubType.NONE, StubType.SHORT_FINAL


def _generate_backward_dates(bond: BondInstrument) -> tuple[list[date], StubType, StubType]:
    step = bond.coupon_frequency.months_per_period
    eom = bond.end_of_month_rule

    if bond.last_coupon_date is not None:
        anchor = bond.last_coupon_date
        rev_dates = [bond.maturity_date, anchor]
        eom_active = eom and is_last_day_of_month(anchor)
        k = 1
        while True:
            prev = add_months(anchor, -k * step, end_of_month=eom_active)
            if prev < bond.issue_date:
                raise ScheduleGenerationError(
                    f"BACKWARD schedule from last_coupon_date ({anchor}) does not land on "
                    f"issue_date ({bond.issue_date})"
                )
            rev_dates.append(prev)
            if prev == bond.issue_date:
                break
            k += 1
        rev_dates.reverse()
        final_stub = classify_final_stub(
            anchor, bond.maturity_date, bond.coupon_frequency, end_of_month_rule=eom
        )
        return rev_dates, StubType.NONE, final_stub

    if bond.first_coupon_date is not None:
        anchor = bond.maturity_date
        rev_dates = [anchor]
        eom_active = eom and is_last_day_of_month(anchor)
        k = 1
        while True:
            prev = add_months(anchor, -k * step, end_of_month=eom_active)
            if prev < bond.first_coupon_date:
                raise ScheduleGenerationError(
                    f"first_coupon_date ({bond.first_coupon_date}) is not aligned with "
                    f"BACKWARD schedule from maturity_date ({anchor})"
                )
            rev_dates.append(prev)
            if prev == bond.first_coupon_date:
                break
            k += 1
        rev_dates.append(bond.issue_date)
        rev_dates.reverse()
        first_stub = classify_first_stub(
            bond.issue_date,
            bond.first_coupon_date,
            bond.coupon_frequency,
            end_of_month_rule=eom,
        )
        return rev_dates, first_stub, StubType.NONE

    anchor = bond.maturity_date
    rev_dates = [anchor]
    eom_active = eom and is_last_day_of_month(anchor)
    k = 1
    while True:
        prev = add_months(anchor, -k * step, end_of_month=eom_active)
        if prev <= bond.issue_date:
            if prev == bond.issue_date:
                rev_dates.append(bond.issue_date)
                rev_dates.reverse()
                return rev_dates, StubType.NONE, StubType.NONE
            break
        rev_dates.append(prev)
        k += 1

    if bond.stub_policy == StubPolicy.LONG:
        if len(rev_dates) < 2:
            raise ScheduleGenerationError(
                "Cannot form LONG_FIRST stub when bond duration is less than one regular period"
            )
        rev_dates.pop()
        rev_dates.append(bond.issue_date)
        rev_dates.reverse()
        return rev_dates, StubType.LONG_FIRST, StubType.NONE

    rev_dates.append(bond.issue_date)
    rev_dates.reverse()
    return rev_dates, StubType.SHORT_FIRST, StubType.NONE


def generate_coupon_schedule(bond: BondInstrument) -> CouponSchedule:
    """Generate a deterministic, unadjusted contractual coupon schedule for a bond."""
    if bond.schedule_generation_rule == ScheduleGenerationRule.FORWARD:
        dates, first_stub, final_stub = _generate_forward_dates(bond)
    elif bond.schedule_generation_rule == ScheduleGenerationRule.BACKWARD:
        dates, first_stub, final_stub = _generate_backward_dates(bond)
    else:
        raise ScheduleGenerationError(
            f"Unsupported schedule_generation_rule: {bond.schedule_generation_rule!r}"
        )

    if len(dates) < 2:
        raise ScheduleGenerationError("Generated schedule must contain at least one period")

    num_periods = len(dates) - 1
    periods: list[CouponPeriod] = []

    for idx in range(num_periods):
        start_d = dates[idx]
        end_d = dates[idx + 1]
        if end_d <= start_d:
            raise ScheduleGenerationError(
                f"Non-increasing schedule boundary: {start_d} -> {end_d}"
            )

        if idx == 0 and first_stub != StubType.NONE:
            stub_type = first_stub
        elif idx == num_periods - 1 and final_stub != StubType.NONE:
            stub_type = final_stub
        else:
            stub_type = StubType.NONE

        ref_periods = build_reference_periods(
            start_d,
            end_d,
            bond.coupon_frequency,
            stub_type,
            end_of_month_rule=bond.end_of_month_rule,
        )

        periods.append(
            CouponPeriod(
                period_number=idx + 1,
                accrual_start=start_d,
                accrual_end=end_d,
                contractual_coupon_date=end_d,
                payment_date=end_d,
                is_stub=(stub_type != StubType.NONE),
                stub_type=stub_type,
                reference_periods=ref_periods,
                dates_unadjusted=True,
            )
        )

    return CouponSchedule(
        bond_id=bond.bond_id,
        periods=tuple(periods),
        generation_rule=bond.schedule_generation_rule,
        end_of_month_rule=bond.end_of_month_rule,
        dates_unadjusted=True,
    )
