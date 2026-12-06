"""DV01 and combined risk-metrics calculation."""

from datetime import date
from decimal import Decimal

from bondiq.cashflows import generate_cash_flows, quantize_monetary
from bondiq.domain import BondInstrument, CashFlow, CouponSchedule
from bondiq.pricing.convexity import calculate_convexity
from bondiq.pricing.duration import calculate_duration
from bondiq.pricing.pricer import price_bond
from bondiq.pricing.result import BondAnalyticsResult, RiskMetricsResult
from bondiq.schedule import generate_coupon_schedule

ONE_BASIS_POINT = Decimal("0.0001")


def calculate_dv01(
    bond: BondInstrument,
    settlement_date: date,
    annual_yield: Decimal,
    schedule: CouponSchedule | None = None,
    cash_flows: list[CashFlow] | None = None,
) -> tuple[Decimal, Decimal]:
    """Calculate (dv01, signed_price_change_1bp) using central finite differences on dirty price.

    DV01 = (DirtyPrice(y - 1bp) - DirtyPrice(y + 1bp)) / 2
    """
    resolved_schedule = schedule or generate_coupon_schedule(bond)
    resolved_cash_flows = cash_flows or generate_cash_flows(bond, resolved_schedule)

    p_down = price_bond(
        bond,
        settlement_date,
        annual_yield - ONE_BASIS_POINT,
        schedule=resolved_schedule,
        cash_flows=resolved_cash_flows,
    ).unrounded_dirty_price
    p_up = price_bond(
        bond,
        settlement_date,
        annual_yield + ONE_BASIS_POINT,
        schedule=resolved_schedule,
        cash_flows=resolved_cash_flows,
    ).unrounded_dirty_price

    dv01_unrounded = (p_down - p_up) / Decimal("2")
    signed_unrounded = (p_up - p_down) / Decimal("2")

    return (
        quantize_monetary(dv01_unrounded, bond.currency),
        quantize_monetary(signed_unrounded, bond.currency),
    )


def calculate_risk_metrics(
    bond: BondInstrument,
    settlement_date: date,
    annual_yield: Decimal,
    schedule: CouponSchedule | None = None,
    cash_flows: list[CashFlow] | None = None,
) -> RiskMetricsResult:
    """Calculate duration, convexity, and DV01 for a bond at a given yield."""
    resolved_schedule = schedule or generate_coupon_schedule(bond)
    resolved_cash_flows = cash_flows or generate_cash_flows(bond, resolved_schedule)

    price_res = price_bond(
        bond,
        settlement_date,
        annual_yield,
        schedule=resolved_schedule,
        cash_flows=resolved_cash_flows,
    )
    macaulay, modified = calculate_duration(
        bond,
        settlement_date,
        annual_yield,
        schedule=resolved_schedule,
        cash_flows=resolved_cash_flows,
    )
    convexity = calculate_convexity(
        bond,
        settlement_date,
        annual_yield,
        schedule=resolved_schedule,
        cash_flows=resolved_cash_flows,
    )
    dv01, signed_1bp = calculate_dv01(
        bond,
        settlement_date,
        annual_yield,
        schedule=resolved_schedule,
        cash_flows=resolved_cash_flows,
    )

    return RiskMetricsResult(
        bond_id=bond.bond_id,
        settlement_date=settlement_date,
        annual_yield=annual_yield,
        dirty_price=price_res.dirty_price,
        clean_price=price_res.clean_price,
        macaulay_duration=macaulay,
        modified_duration=modified,
        convexity=convexity,
        dv01=dv01,
        signed_price_change_1bp=signed_1bp,
        currency=bond.currency,
    )


def calculate_bond_analytics(
    bond: BondInstrument,
    settlement_date: date,
    annual_yield: Decimal,
) -> BondAnalyticsResult:
    """Compute a complete pricing + risk analytics snapshot."""
    schedule = generate_coupon_schedule(bond)
    cash_flows = generate_cash_flows(bond, schedule)
    price_res = price_bond(
        bond, settlement_date, annual_yield, schedule=schedule, cash_flows=cash_flows
    )
    risk_res = calculate_risk_metrics(
        bond, settlement_date, annual_yield, schedule=schedule, cash_flows=cash_flows
    )
    return BondAnalyticsResult(price=price_res, risk=risk_res)
