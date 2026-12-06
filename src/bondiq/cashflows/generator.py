"""Deterministic coupon and principal cash-flow generator."""

from decimal import ROUND_HALF_UP, Decimal

from bondiq.conventions import year_fraction
from bondiq.domain import (
    CURRENCY_PRECISION,
    BondInstrument,
    CashFlow,
    CashFlowGenerationError,
    CashFlowType,
    CouponSchedule,
)


def quantize_monetary(amount: Decimal, currency: str) -> Decimal:
    """Round a Decimal monetary amount using currency precision and ROUND_HALF_UP."""
    if currency not in CURRENCY_PRECISION:
        raise CashFlowGenerationError(f"No rounding precision configured for currency '{currency}'")
    precision = CURRENCY_PRECISION[currency]
    quantum = Decimal("1") if precision == 0 else Decimal(f"1e-{precision}")
    return amount.quantize(quantum, rounding=ROUND_HALF_UP)


def generate_cash_flows(bond: BondInstrument, schedule: CouponSchedule) -> list[CashFlow]:
    """Generate deterministic coupon and bullet principal cash flows for a bond schedule."""
    if schedule.bond_id != bond.bond_id:
        raise CashFlowGenerationError(
            f"Schedule bond_id ({schedule.bond_id}) does not match bond ({bond.bond_id})"
        )
    if not schedule.periods:
        raise CashFlowGenerationError("CouponSchedule must contain at least one period")
    if schedule.periods[-1].accrual_end != bond.maturity_date:
        raise CashFlowGenerationError(
            f"Schedule final accrual_end ({schedule.periods[-1].accrual_end}) "
            f"does not match bond maturity_date ({bond.maturity_date})"
        )

    zero_money = quantize_monetary(Decimal("0"), bond.currency)
    face_money = quantize_monetary(bond.face_value, bond.currency)
    num_periods = len(schedule.periods)
    cash_flows: list[CashFlow] = []

    for idx, period in enumerate(schedule.periods):
        is_final = idx == (num_periods - 1)
        yf = year_fraction(
            period.accrual_start,
            period.accrual_end,
            bond.day_count_convention,
            reference_period=period.reference_periods,
            maturity_date=bond.maturity_date,
        )
        unrounded_coupon = bond.face_value * bond.coupon_rate * yf
        coupon_amount = quantize_monetary(unrounded_coupon, bond.currency)
        principal_amount = face_money if is_final else zero_money
        total_amount = coupon_amount + principal_amount

        if is_final:
            cf_type = (
                CashFlowType.PRINCIPAL
                if bond.coupon_rate == Decimal("0")
                else CashFlowType.COUPON_AND_PRINCIPAL
            )
        else:
            cf_type = CashFlowType.COUPON

        cash_flows.append(
            CashFlow(
                bond_id=bond.bond_id,
                period_number=period.period_number,
                accrual_start=period.accrual_start,
                accrual_end=period.accrual_end,
                payment_date=period.payment_date,
                year_fraction=yf,
                unrounded_coupon_amount=unrounded_coupon,
                coupon_amount=coupon_amount,
                principal_amount=principal_amount,
                total_amount=total_amount,
                currency=bond.currency,
                cash_flow_type=cf_type,
                dates_unadjusted=period.dates_unadjusted,
            )
        )

    return cash_flows
