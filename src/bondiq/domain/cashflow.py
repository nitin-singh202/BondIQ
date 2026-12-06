"""Deterministic cash-flow domain model."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from uuid import UUID

from bondiq.domain.enums import CashFlowType


@dataclass(frozen=True, slots=True)
class CashFlow:
    """A single deterministic coupon and/or principal cash-flow event."""

    bond_id: UUID | str
    period_number: int
    accrual_start: date
    accrual_end: date
    payment_date: date
    year_fraction: Decimal
    unrounded_coupon_amount: Decimal
    coupon_amount: Decimal
    principal_amount: Decimal
    total_amount: Decimal
    currency: str
    cash_flow_type: CashFlowType
    dates_unadjusted: bool = True
