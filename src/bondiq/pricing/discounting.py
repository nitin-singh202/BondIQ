"""Discounting helpers for future bond cash flows."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from bondiq.conventions import year_fraction
from bondiq.domain import BondInstrument, CashFlow, CouponSchedule
from bondiq.pricing.accrued_interest import find_active_coupon_period, validate_settlement_date
from bondiq.pricing.exceptions import InvalidYieldError


@dataclass(frozen=True, slots=True)
class DiscountedCashFlowTerm:
    """A single future cash flow paired with its time-in-years and discounted PV."""

    cash_flow: CashFlow
    time_years: float
    periods_to_payment: float
    present_value: float


def validate_annual_yield(annual_yield: Decimal | float, payments_per_year: int) -> float:
    """Validate that (1 + y / m) > 0 and yield is finite."""
    y = float(annual_yield)
    if not (-payments_per_year < y < 1e6):
        raise InvalidYieldError(
            f"annual_yield ({annual_yield}) violates compounding domain "
            f"(1 + y/{payments_per_year} must be > 0)"
        )
    if (1.0 + y / payments_per_year) <= 0.0:
        raise InvalidYieldError(
            f"annual_yield ({annual_yield}) yields non-positive compounding factor"
        )
    return y


def compute_future_cash_flow_times(
    bond: BondInstrument,
    schedule: CouponSchedule,
    cash_flows: list[CashFlow],
    settlement_date: date,
) -> list[tuple[CashFlow, float]]:
    """Compute cumulative time in years from settlement_date to each future payment date.

    Uses the bond's day-count convention and period reference-period context so regular
    periods, short/long stubs, and settlement between coupon dates are priced consistently.
    """
    validate_settlement_date(bond, settlement_date)
    active_idx, active_period = find_active_coupon_period(schedule, settlement_date)

    t_first = float(
        year_fraction(
            settlement_date,
            active_period.accrual_end,
            bond.day_count_convention,
            reference_period=active_period.reference_periods,
            maturity_date=bond.maturity_date,
        )
    )

    cumulative_t = t_first
    terms: list[tuple[CashFlow, float]] = []

    for idx in range(active_idx, len(schedule.periods)):
        if idx > active_idx:
            period = schedule.periods[idx]
            dt = float(
                year_fraction(
                    period.accrual_start,
                    period.accrual_end,
                    bond.day_count_convention,
                    reference_period=period.reference_periods,
                    maturity_date=bond.maturity_date,
                )
            )
            cumulative_t += dt

        cf = cash_flows[idx]
        if cf.payment_date > settlement_date:
            terms.append((cf, cumulative_t))

    return terms


def discount_cash_flows(
    bond: BondInstrument,
    schedule: CouponSchedule,
    cash_flows: list[CashFlow],
    settlement_date: date,
    annual_yield: Decimal | float,
) -> list[DiscountedCashFlowTerm]:
    """Discount all future cash flows under nominal annual yield compounded m times/year."""
    m = bond.coupon_frequency.payments_per_year
    y = validate_annual_yield(annual_yield, m)
    base = 1.0 + (y / m)

    cf_times = compute_future_cash_flow_times(bond, schedule, cash_flows, settlement_date)
    discounted: list[DiscountedCashFlowTerm] = []

    for cf, t_years in cf_times:
        periods = m * t_years
        unrounded_total = float(cf.unrounded_coupon_amount + cf.principal_amount)
        pv = unrounded_total * (base ** (-periods))
        discounted.append(
            DiscountedCashFlowTerm(
                cash_flow=cf,
                time_years=t_years,
                periods_to_payment=periods,
                present_value=pv,
            )
        )

    return discounted
