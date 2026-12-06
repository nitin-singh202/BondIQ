"""Convention-aware accrued interest calculation."""

from datetime import date
from decimal import Decimal

from bondiq.cashflows import generate_cash_flows, quantize_monetary
from bondiq.conventions import year_fraction
from bondiq.domain import BondInstrument, CashFlow, CouponPeriod, CouponSchedule
from bondiq.pricing.exceptions import InvalidSettlementDateError
from bondiq.pricing.result import AccruedInterestResult
from bondiq.schedule import generate_coupon_schedule


def validate_settlement_date(bond: BondInstrument, settlement_date: date) -> None:
    """Validate that settlement_date falls within [issue_date, maturity_date)."""
    if settlement_date < bond.issue_date:
        raise InvalidSettlementDateError(
            f"settlement_date ({settlement_date}) cannot precede issue_date ({bond.issue_date})"
        )
    if settlement_date >= bond.maturity_date:
        raise InvalidSettlementDateError(
            f"settlement_date ({settlement_date}) must precede maturity_date ({bond.maturity_date})"
        )


def find_active_coupon_period(
    schedule: CouponSchedule, settlement_date: date
) -> tuple[int, CouponPeriod]:
    """Return (index, CouponPeriod) containing settlement_date in [accrual_start, accrual_end)."""
    for idx, period in enumerate(schedule.periods):
        if period.accrual_start <= settlement_date < period.accrual_end:
            return idx, period
    raise InvalidSettlementDateError(
        f"settlement_date ({settlement_date}) does not fall within any coupon accrual period"
    )


def calculate_accrued_interest(
    bond: BondInstrument,
    settlement_date: date,
    schedule: CouponSchedule | None = None,
    cash_flows: list[CashFlow] | None = None,
) -> AccruedInterestResult:
    """Calculate convention-aware accrued interest at settlement_date.

    On a coupon date (settlement_date == accrual_start), accrued interest is zero
    and the coupon due on settlement_date is not included in future cash flows.
    """
    validate_settlement_date(bond, settlement_date)
    resolved_schedule = schedule or generate_coupon_schedule(bond)
    if cash_flows is None:
        generate_cash_flows(bond, resolved_schedule)

    _, active_period = find_active_coupon_period(resolved_schedule, settlement_date)

    if settlement_date == active_period.accrual_start or bond.coupon_rate == Decimal("0"):
        zero_money = quantize_monetary(Decimal("0"), bond.currency)
        return AccruedInterestResult(
            bond_id=bond.bond_id,
            settlement_date=settlement_date,
            accrued_interest=zero_money,
            unrounded_accrued_interest=Decimal("0"),
            accrual_fraction=Decimal("0"),
            previous_coupon_date=active_period.accrual_start,
            next_coupon_date=active_period.accrual_end,
            currency=bond.currency,
            day_count_convention=bond.day_count_convention,
        )

    yf_accrued = year_fraction(
        active_period.accrual_start,
        settlement_date,
        bond.day_count_convention,
        reference_period=active_period.reference_periods,
        maturity_date=bond.maturity_date,
    )
    yf_period = year_fraction(
        active_period.accrual_start,
        active_period.accrual_end,
        bond.day_count_convention,
        reference_period=active_period.reference_periods,
        maturity_date=bond.maturity_date,
    )
    accrual_fraction = yf_accrued / yf_period if yf_period > Decimal("0") else Decimal("0")
    unrounded_accrued = bond.face_value * bond.coupon_rate * yf_accrued
    rounded_accrued = quantize_monetary(unrounded_accrued, bond.currency)

    return AccruedInterestResult(
        bond_id=bond.bond_id,
        settlement_date=settlement_date,
        accrued_interest=rounded_accrued,
        unrounded_accrued_interest=unrounded_accrued,
        accrual_fraction=accrual_fraction,
        previous_coupon_date=active_period.accrual_start,
        next_coupon_date=active_period.accrual_end,
        currency=bond.currency,
        day_count_convention=bond.day_count_convention,
    )
