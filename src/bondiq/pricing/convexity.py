"""Analytical annualized bond convexity calculation."""

from datetime import date
from decimal import Decimal

from bondiq.cashflows import generate_cash_flows
from bondiq.domain import BondInstrument, CashFlow, CouponSchedule
from bondiq.pricing.discounting import discount_cash_flows, validate_annual_yield
from bondiq.pricing.exceptions import PricingError
from bondiq.schedule import generate_coupon_schedule


def calculate_convexity(
    bond: BondInstrument,
    settlement_date: date,
    annual_yield: Decimal,
    schedule: CouponSchedule | None = None,
    cash_flows: list[CashFlow] | None = None,
) -> Decimal:
    """Calculate annualized convexity under nominal annual yield compounded m times/year.

    Formula:
        Convexity = sum(t_i * (t_i + 1/m) * PV_i) / (DirtyPrice * (1 + y/m)^2)
    """
    m = bond.coupon_frequency.payments_per_year
    y = validate_annual_yield(annual_yield, m)

    resolved_schedule = schedule or generate_coupon_schedule(bond)
    resolved_cash_flows = cash_flows or generate_cash_flows(bond, resolved_schedule)
    terms = discount_cash_flows(
        bond, resolved_schedule, resolved_cash_flows, settlement_date, annual_yield
    )

    dirty_price = sum(t.present_value for t in terms)
    if dirty_price <= 0.0:
        raise PricingError("Dirty price must be positive to compute convexity")

    base = 1.0 + y / m
    weighted_second_moment = sum(
        t.time_years * (t.time_years + 1.0 / m) * t.present_value for t in terms
    )
    convexity_val = weighted_second_moment / (dirty_price * (base**2))
    return Decimal(str(convexity_val)).quantize(Decimal("1e-8"))
