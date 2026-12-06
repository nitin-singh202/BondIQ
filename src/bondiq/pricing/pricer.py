"""Deterministic clean and dirty bond pricer."""

from datetime import date
from decimal import Decimal

from bondiq.cashflows import generate_cash_flows, quantize_monetary
from bondiq.domain import BondInstrument, CashFlow, CouponSchedule
from bondiq.pricing.accrued_interest import calculate_accrued_interest
from bondiq.pricing.discounting import discount_cash_flows
from bondiq.pricing.exceptions import InvalidYieldError
from bondiq.pricing.result import PriceResult
from bondiq.schedule import generate_coupon_schedule


def _validate_finite_yield_decimal(annual_yield: Decimal) -> Decimal:
    if isinstance(annual_yield, bool) or not isinstance(annual_yield, Decimal):
        raise InvalidYieldError(
            f"annual_yield must be a Decimal, got {type(annual_yield).__name__}"
        )
    if not annual_yield.is_finite():
        raise InvalidYieldError(f"annual_yield must be finite, got {annual_yield}")
    return annual_yield


def price_bond(
    bond: BondInstrument,
    settlement_date: date,
    annual_yield: Decimal,
    schedule: CouponSchedule | None = None,
    cash_flows: list[CashFlow] | None = None,
) -> PriceResult:
    """Price a fixed-rate bullet bond given settlement_date and nominal annual yield."""
    resolved_yield = _validate_finite_yield_decimal(annual_yield)
    resolved_schedule = schedule or generate_coupon_schedule(bond)
    resolved_cash_flows = cash_flows or generate_cash_flows(bond, resolved_schedule)

    accrued_res = calculate_accrued_interest(
        bond, settlement_date, schedule=resolved_schedule, cash_flows=resolved_cash_flows
    )
    discounted_terms = discount_cash_flows(
        bond, resolved_schedule, resolved_cash_flows, settlement_date, resolved_yield
    )

    unrounded_dirty = Decimal(str(sum(term.present_value for term in discounted_terms)))
    unrounded_clean = unrounded_dirty - accrued_res.unrounded_accrued_interest

    dirty_price = quantize_monetary(unrounded_dirty, bond.currency)
    clean_price = dirty_price - accrued_res.accrued_interest

    return PriceResult(
        bond_id=bond.bond_id,
        settlement_date=settlement_date,
        annual_yield=resolved_yield,
        compounding_frequency=bond.coupon_frequency,
        dirty_price=dirty_price,
        clean_price=clean_price,
        accrued_interest=accrued_res.accrued_interest,
        unrounded_dirty_price=unrounded_dirty,
        unrounded_clean_price=unrounded_clean,
        currency=bond.currency,
        future_cash_flow_count=len(discounted_terms),
    )
