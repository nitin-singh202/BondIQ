"""Pydantic v2 API schemas for quantitative analytics, scenarios, sensitivity, and batch pricing."""

from datetime import date
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel

from bondiq.analytics.domain import (
    BatchPricingItemResult,
    BatchPricingResult,
    ScenarioAnalysisResult,
    ScenarioValuationItem,
    SensitivityPoint,
    SensitivityProfileResult,
    YieldShiftScenario,
)
from bondiq.schemas.pricing import BondPriceResponse, BondRiskResponse


class YieldShiftScenarioInput(BaseModel):
    """Input definition for a single parallel yield-shift scenario."""

    scenario_id: str
    shift_bps: Decimal
    label: str | None = None

    def to_domain(self) -> YieldShiftScenario:
        """Convert API input to domain YieldShiftScenario."""
        return YieldShiftScenario(
            scenario_id=self.scenario_id,
            shift_bps=self.shift_bps,
            label=self.label,
        )


class ScenarioAnalysisRequest(BaseModel):
    """Request payload for parallel yield-shift scenario analysis."""

    bond_id: UUID
    settlement_date: date
    base_yield: Decimal
    scenarios: list[YieldShiftScenarioInput] | None = None


class ScenarioValuationItemResponse(BaseModel):
    """Single scenario valuation item with exact M3 prices and analytical approximations."""

    scenario_id: str
    shift_bps: Decimal
    label: str | None
    base_yield: Decimal
    scenario_yield: Decimal
    dirty_price: Decimal
    clean_price: Decimal
    accrued_interest: Decimal
    dirty_price_change: Decimal
    clean_price_change: Decimal
    dirty_price_pct_change: Decimal
    clean_price_pct_change: Decimal
    duration_approx_dirty_change: Decimal
    duration_convexity_approx_dirty_change: Decimal
    approximation_error_duration_only: Decimal
    approximation_error_duration_convexity: Decimal

    @classmethod
    def from_domain(cls, item: ScenarioValuationItem) -> "ScenarioValuationItemResponse":
        return cls(
            scenario_id=item.scenario_id,
            shift_bps=item.shift_bps,
            label=item.label,
            base_yield=item.base_yield,
            scenario_yield=item.scenario_yield,
            dirty_price=item.dirty_price,
            clean_price=item.clean_price,
            accrued_interest=item.accrued_interest,
            dirty_price_change=item.dirty_price_change,
            clean_price_change=item.clean_price_change,
            dirty_price_pct_change=item.dirty_price_pct_change,
            clean_price_pct_change=item.clean_price_pct_change,
            duration_approx_dirty_change=item.duration_approx_dirty_change,
            duration_convexity_approx_dirty_change=item.duration_convexity_approx_dirty_change,
            approximation_error_duration_only=item.approximation_error_duration_only,
            approximation_error_duration_convexity=item.approximation_error_duration_convexity,
        )


class ScenarioAnalysisResponse(BaseModel):
    """Response payload for parallel yield-shift scenario analysis."""

    bond_id: UUID
    settlement_date: date
    currency: str
    base_yield: Decimal
    base_dirty_price: Decimal
    base_clean_price: Decimal
    base_accrued_interest: Decimal
    modified_duration: Decimal
    convexity: Decimal
    dv01: Decimal
    scenarios: list[ScenarioValuationItemResponse]

    @classmethod
    def from_domain(cls, res: ScenarioAnalysisResult) -> "ScenarioAnalysisResponse":
        return cls(
            bond_id=UUID(str(res.bond_id)),
            settlement_date=res.settlement_date,
            currency=res.currency,
            base_yield=res.base_yield,
            base_dirty_price=res.base_dirty_price,
            base_clean_price=res.base_clean_price,
            base_accrued_interest=res.base_accrued_interest,
            modified_duration=res.modified_duration,
            convexity=res.convexity,
            dv01=res.dv01,
            scenarios=[ScenarioValuationItemResponse.from_domain(s) for s in res.scenarios],
        )


class SensitivityAnalysisRequest(BaseModel):
    """Request payload for price-yield sensitivity profile computation."""

    bond_id: UUID
    settlement_date: date
    base_yield: Decimal
    shift_bps_list: list[Decimal] | None = None
    min_shift_bps: Decimal = Decimal("-200")
    max_shift_bps: Decimal = Decimal("200")
    step_bps: Decimal = Decimal("25")


class SensitivityPointResponse(BaseModel):
    """Single point in a price-yield sensitivity profile."""

    shift_bps: Decimal
    yield_value: Decimal
    dirty_price: Decimal
    clean_price: Decimal
    accrued_interest: Decimal
    dirty_price_change: Decimal
    clean_price_change: Decimal
    dirty_price_pct_change: Decimal
    clean_price_pct_change: Decimal
    duration_approx_dirty_price: Decimal
    duration_convexity_approx_dirty_price: Decimal

    @classmethod
    def from_domain(cls, pt: SensitivityPoint) -> "SensitivityPointResponse":
        return cls(
            shift_bps=pt.shift_bps,
            yield_value=pt.yield_value,
            dirty_price=pt.dirty_price,
            clean_price=pt.clean_price,
            accrued_interest=pt.accrued_interest,
            dirty_price_change=pt.dirty_price_change,
            clean_price_change=pt.clean_price_change,
            dirty_price_pct_change=pt.dirty_price_pct_change,
            clean_price_pct_change=pt.clean_price_pct_change,
            duration_approx_dirty_price=pt.duration_approx_dirty_price,
            duration_convexity_approx_dirty_price=pt.duration_convexity_approx_dirty_price,
        )


class SensitivityProfileResponse(BaseModel):
    """Response payload for price-yield sensitivity profile."""

    bond_id: UUID
    settlement_date: date
    currency: str
    base_yield: Decimal
    base_dirty_price: Decimal
    base_clean_price: Decimal
    base_accrued_interest: Decimal
    modified_duration: Decimal
    convexity: Decimal
    dv01: Decimal
    points: list[SensitivityPointResponse]

    @classmethod
    def from_domain(cls, res: SensitivityProfileResult) -> "SensitivityProfileResponse":
        return cls(
            bond_id=UUID(str(res.bond_id)),
            settlement_date=res.settlement_date,
            currency=res.currency,
            base_yield=res.base_yield,
            base_dirty_price=res.base_dirty_price,
            base_clean_price=res.base_clean_price,
            base_accrued_interest=res.base_accrued_interest,
            modified_duration=res.modified_duration,
            convexity=res.convexity,
            dv01=res.dv01,
            points=[SensitivityPointResponse.from_domain(p) for p in res.points],
        )


class BatchPricingItemInput(BaseModel):
    """Single item in a batch bond-pricing request."""

    item_id: str
    bond_id: UUID
    settlement_date: date
    annual_yield: Decimal
    include_risk_metrics: bool = False


class BatchPricingRequest(BaseModel):
    """Request payload for deterministic batch bond pricing."""

    items: list[BatchPricingItemInput]
    use_cache: bool = True


class BatchPricingItemResponse(BaseModel):
    """Per-item outcome in a batch pricing response."""

    index: int
    item_id: str
    bond_id: UUID
    status: Literal["success", "error"]
    price: BondPriceResponse | None = None
    risk: BondRiskResponse | None = None
    error_code: str | None = None
    error_message: str | None = None

    @classmethod
    def from_domain(cls, item: BatchPricingItemResult) -> "BatchPricingItemResponse":
        return cls(
            index=item.index,
            item_id=item.item_id,
            bond_id=UUID(str(item.bond_id)),
            status=item.status,
            price=BondPriceResponse.from_domain(item.price) if item.price is not None else None,
            risk=BondRiskResponse.from_domain(item.risk) if item.risk is not None else None,
            error_code=item.error_code,
            error_message=item.error_message,
        )


class BatchPricingResponse(BaseModel):
    """Response payload for deterministic batch bond pricing."""

    total_items: int
    succeeded_count: int
    failed_count: int
    elapsed_ms: float
    items: list[BatchPricingItemResponse]

    @classmethod
    def from_domain(cls, res: BatchPricingResult) -> "BatchPricingResponse":
        return cls(
            total_items=res.total_items,
            succeeded_count=res.succeeded_count,
            failed_count=res.failed_count,
            elapsed_ms=res.elapsed_ms,
            items=[BatchPricingItemResponse.from_domain(i) for i in res.items],
        )
