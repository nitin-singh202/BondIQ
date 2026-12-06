"""Immutable result models for deterministic bond pricing and risk analytics."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from uuid import UUID

from bondiq.domain.enums import CouponFrequency, DayCountConvention


@dataclass(frozen=True, slots=True)
class AccruedInterestResult:
    """Result of convention-aware accrued interest calculation."""

    bond_id: UUID | str
    settlement_date: date
    accrued_interest: Decimal
    unrounded_accrued_interest: Decimal
    accrual_fraction: Decimal
    previous_coupon_date: date
    next_coupon_date: date
    currency: str
    day_count_convention: DayCountConvention


@dataclass(frozen=True, slots=True)
class PriceResult:
    """Result of deterministic discounted cash-flow bond pricing."""

    bond_id: UUID | str
    settlement_date: date
    annual_yield: Decimal
    compounding_frequency: CouponFrequency
    dirty_price: Decimal
    clean_price: Decimal
    accrued_interest: Decimal
    unrounded_dirty_price: Decimal
    unrounded_clean_price: Decimal
    currency: str
    future_cash_flow_count: int


@dataclass(frozen=True, slots=True)
class YieldSolveResult:
    """Result and convergence metadata from numerical YTM solving."""

    bond_id: UUID | str
    settlement_date: date
    annual_ytm: Decimal
    dirty_price: Decimal
    clean_price: Decimal
    accrued_interest: Decimal
    solver_name: str
    converged: bool
    iterations: int
    pricing_residual: Decimal
    abs_tolerance: float
    rel_tolerance: float
    currency: str


@dataclass(frozen=True, slots=True)
class RiskMetricsResult:
    """First- and second-order interest rate sensitivity metrics."""

    bond_id: UUID | str
    settlement_date: date
    annual_yield: Decimal
    dirty_price: Decimal
    clean_price: Decimal
    macaulay_duration: Decimal
    modified_duration: Decimal
    convexity: Decimal
    dv01: Decimal
    signed_price_change_1bp: Decimal
    currency: str


@dataclass(frozen=True, slots=True)
class BondAnalyticsResult:
    """Combined pricing and risk analytics snapshot."""

    price: PriceResult
    risk: RiskMetricsResult
