"""Macaulay and Modified duration calculations."""

from datetime import date
from decimal import Decimal

from bondiq.cashflows import generate_cash_flows
from bondiq.domain import BondInstrument, CashFlow, CouponSchedule
from bondiq.pricing.discounting import discount_cash_flows, validate_annual_yield
from bondiq.pricing.exceptions import PricingError
from bondiq.schedule import generate_coupon_schedule


def calculate_duration(
    bond: BondInstrument,
    settlement_date: date,
    annual_yield: Decimal,
    schedule: CouponSchedule | None = None,
    cash_flows: list[CashFlow] | None = None,
) -> tuple[Decimal, Decimal]:
    """Calculate (macaulay_duration, modified_duration) in years."""
    m = bond.coupon_frequency.payments_per_year
    y = validate_annual_yield(annual_yield, m)

    resolved_schedule = schedule or generate_coupon_schedule(bond)
    resolved_cash_flows = cash_flows or generate_cash_flows(bond, resolved_schedule)
    terms = discount_cash_flows(
        bond, resolved_schedule, resolved_cash_flows, settlement_date, annual_yield
    )

    dirty_price = sum(t.present_value for t in terms)
    if dirty_price <= 0.0:
        raise PricingError("Dirty price must be positive to compute duration")

    weighted_time = sum(t.time_years * t.present_value for t in terms)
    macaulay = weighted_time / dirty_price
    modified = macaulay / (1.0 + y / m)

    return (
        Decimal(str(macaulay)).quantize(Decimal("1e-8")),
        Decimal(str(modified)).quantize(Decimal("1e-8")),
    )
