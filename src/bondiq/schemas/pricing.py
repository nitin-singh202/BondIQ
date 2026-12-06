"""Pydantic v2 API schemas for deterministic bond pricing and risk endpoints."""

from datetime import date
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel

from bondiq.domain import CouponFrequency
from bondiq.pricing.result import (
    BondAnalyticsResult,
    PriceResult,
    RiskMetricsResult,
    YieldSolveResult,
)


class BondPriceRequest(BaseModel):
    """Request payload for clean/dirty price calculation."""

    bond_id: UUID
    settlement_date: date
    annual_yield: Decimal


class BondYTMRequest(BaseModel):
    """Request payload for YTM solving from dirty or clean price."""

    bond_id: UUID
    settlement_date: date
    dirty_price: Decimal | None = None
    clean_price: Decimal | None = None


class BondRiskRequest(BaseModel):
    """Request payload for risk metrics and analytics."""

    bond_id: UUID
    settlement_date: date
    annual_yield: Decimal


class BondPriceResponse(BaseModel):
    """Response payload for deterministic bond pricing."""

    bond_id: UUID
    settlement_date: date
    annual_yield: Decimal
    compounding_frequency: CouponFrequency
    dirty_price: Decimal
    clean_price: Decimal
    accrued_interest: Decimal
    currency: str
    future_cash_flow_count: int

    @classmethod
    def from_domain(cls, res: PriceResult) -> "BondPriceResponse":
        return cls(
            bond_id=UUID(str(res.bond_id)),
            settlement_date=res.settlement_date,
            annual_yield=res.annual_yield,
            compounding_frequency=res.compounding_frequency,
            dirty_price=res.dirty_price,
            clean_price=res.clean_price,
            accrued_interest=res.accrued_interest,
            currency=res.currency,
            future_cash_flow_count=res.future_cash_flow_count,
        )


class BondYTMResponse(BaseModel):
    """Response payload for YTM root-finding with solver convergence metadata."""

    bond_id: UUID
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

    @classmethod
    def from_domain(cls, res: YieldSolveResult) -> "BondYTMResponse":
        return cls(
            bond_id=UUID(str(res.bond_id)),
            settlement_date=res.settlement_date,
            annual_ytm=res.annual_ytm,
            dirty_price=res.dirty_price,
            clean_price=res.clean_price,
            accrued_interest=res.accrued_interest,
            solver_name=res.solver_name,
            converged=res.converged,
            iterations=res.iterations,
            pricing_residual=res.pricing_residual,
            abs_tolerance=res.abs_tolerance,
            rel_tolerance=res.rel_tolerance,
            currency=res.currency,
        )


class BondRiskResponse(BaseModel):
    """Response payload for duration, convexity, and DV01."""

    bond_id: UUID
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

    @classmethod
    def from_domain(cls, res: RiskMetricsResult) -> "BondRiskResponse":
        return cls(
            bond_id=UUID(str(res.bond_id)),
            settlement_date=res.settlement_date,
            annual_yield=res.annual_yield,
            dirty_price=res.dirty_price,
            clean_price=res.clean_price,
            macaulay_duration=res.macaulay_duration,
            modified_duration=res.modified_duration,
            convexity=res.convexity,
            dv01=res.dv01,
            signed_price_change_1bp=res.signed_price_change_1bp,
            currency=res.currency,
        )


class BondAnalyticsResponse(BaseModel):
    """Combined pricing and risk analytics response."""

    price: BondPriceResponse
    risk: BondRiskResponse

    @classmethod
    def from_domain(cls, res: BondAnalyticsResult) -> "BondAnalyticsResponse":
        return cls(
            price=BondPriceResponse.from_domain(res.price),
            risk=BondRiskResponse.from_domain(res.risk),
        )
