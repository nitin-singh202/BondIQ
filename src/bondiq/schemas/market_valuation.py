"""Pydantic v2 API schemas for market-aware bond valuation endpoints."""

from datetime import date
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel

from bondiq.market_data.enums import (
    CompoundingConvention,
    CurveType,
    DataQualityStatus,
    InterpolationMethod,
    SpreadType,
    YieldSemantics,
)
from bondiq.market_valuation.domain import (
    MarketAwareValuationResult,
    MarketPriceComparisonResult,
    ObservedPriceBasis,
    ResolvedMarketYield,
    ValuationClassification,
    ValuationProvenance,
)


class MarketValuationApiRequest(BaseModel):
    bond_id: UUID
    settlement_date: date
    valuation_date: date
    snapshot_id: UUID | None = None
    spread_id: UUID | None = None
    expected_spread_type: SpreadType | None = None
    market: str | None = None
    preferred_curve_type: CurveType = CurveType.TREASURY_REFERENCE
    interpolation_method: InterpolationMethod = InterpolationMethod.LINEAR
    allow_extrapolation: bool = False
    allow_stale: bool = False


class HistoricalReplayApiRequest(BaseModel):
    bond_id: UUID
    settlement_date: date
    valuation_date: date
    snapshot_id: UUID
    spread_id: UUID | None = None
    expected_spread_type: SpreadType | None = None
    market: str | None = None
    preferred_curve_type: CurveType = CurveType.TREASURY_REFERENCE
    interpolation_method: InterpolationMethod = InterpolationMethod.LINEAR
    allow_extrapolation: bool = False


class MarketComparisonApiRequest(MarketValuationApiRequest):
    observed_price: Decimal | None = None
    observed_currency: str | None = None
    price_basis: ObservedPriceBasis = ObservedPriceBasis.CLEAN


class ValuationProvenanceResponse(BaseModel):
    curve_id: UUID
    curve_name: str
    curve_version: int
    curve_valuation_date: date
    yield_semantics: YieldSemantics
    compounding_convention: CompoundingConvention
    interpolation_method: InterpolationMethod
    source_id: UUID
    observation_ids: list[UUID]
    snapshot_id: UUID | None
    spread_id: UUID | None
    spread_type: SpreadType | None
    selection_reason: str

    @classmethod
    def from_domain(cls, p: ValuationProvenance) -> "ValuationProvenanceResponse":
        return cls(
            curve_id=UUID(str(p.curve_id)),
            curve_name=p.curve_name,
            curve_version=p.curve_version,
            curve_valuation_date=p.curve_valuation_date,
            yield_semantics=p.yield_semantics,
            compounding_convention=p.compounding_convention,
            interpolation_method=p.interpolation_method,
            source_id=UUID(str(p.source_id)),
            observation_ids=[UUID(str(x)) for x in p.observation_ids],
            snapshot_id=UUID(str(p.snapshot_id)) if p.snapshot_id else None,
            spread_id=UUID(str(p.spread_id)) if p.spread_id else None,
            spread_type=p.spread_type,
            selection_reason=p.selection_reason,
        )


class ResolvedMarketYieldResponse(BaseModel):
    bond_id: UUID
    reference_curve_id: UUID
    curve_version: int
    curve_valuation_date: date
    interpolated_reference_yield: Decimal
    reference_yield_semantics: YieldSemantics
    interpolation_method: InterpolationMethod
    target_tenor_years: Decimal
    spread_type: SpreadType | None
    spread_bps: Decimal | None
    spread_decimal: Decimal | None
    resolved_market_yield: Decimal
    source_observation_ids: list[UUID]
    snapshot_id: UUID | None
    data_quality_status: DataQualityStatus
    currency: str
    provenance: ValuationProvenanceResponse
    valuation_classification: ValuationClassification
    warnings: list[str]

    @classmethod
    def from_domain(cls, r: ResolvedMarketYield) -> "ResolvedMarketYieldResponse":
        return cls(
            bond_id=UUID(str(r.bond_id)),
            reference_curve_id=UUID(str(r.reference_curve_id)),
            curve_version=r.curve_version,
            curve_valuation_date=r.curve_valuation_date,
            interpolated_reference_yield=r.interpolated_reference_yield,
            reference_yield_semantics=r.reference_yield_semantics,
            interpolation_method=r.interpolation_method,
            target_tenor_years=r.target_tenor_years,
            spread_type=r.spread_type,
            spread_bps=r.spread_bps,
            spread_decimal=r.spread_decimal,
            resolved_market_yield=r.resolved_market_yield,
            source_observation_ids=[UUID(str(x)) for x in r.source_observation_ids],
            snapshot_id=UUID(str(r.snapshot_id)) if r.snapshot_id else None,
            data_quality_status=r.data_quality_status,
            currency=r.currency,
            provenance=ValuationProvenanceResponse.from_domain(r.provenance),
            valuation_classification=r.valuation_classification,
            warnings=list(r.warnings),
        )


class MarketAwareValuationResponse(BaseModel):
    bond_id: UUID
    valuation_date: date
    settlement_date: date
    snapshot_id: UUID | None
    resolved_market_yield: ResolvedMarketYieldResponse
    pricing_yield: Decimal
    clean_price: Decimal
    dirty_price: Decimal
    accrued_interest: Decimal
    currency: str
    macaulay_duration: Decimal
    modified_duration: Decimal
    convexity: Decimal
    dv01: Decimal
    provenance: ValuationProvenanceResponse
    valuation_classification: ValuationClassification
    warnings: list[str]

    @classmethod
    def from_domain(cls, v: MarketAwareValuationResult) -> "MarketAwareValuationResponse":
        return cls(
            bond_id=UUID(str(v.bond_id)),
            valuation_date=v.valuation_date,
            settlement_date=v.settlement_date,
            snapshot_id=UUID(str(v.snapshot_id)) if v.snapshot_id else None,
            resolved_market_yield=ResolvedMarketYieldResponse.from_domain(v.resolved_market_yield),
            pricing_yield=v.pricing_yield,
            clean_price=v.clean_price,
            dirty_price=v.dirty_price,
            accrued_interest=v.accrued_interest,
            currency=v.currency,
            macaulay_duration=v.macaulay_duration,
            modified_duration=v.modified_duration,
            convexity=v.convexity,
            dv01=v.dv01,
            provenance=ValuationProvenanceResponse.from_domain(v.provenance),
            valuation_classification=v.valuation_classification,
            warnings=list(v.warnings),
        )


class MarketPriceComparisonResponse(BaseModel):
    bond_id: UUID
    valuation_date: date
    settlement_date: date
    theoretical_price_basis: ObservedPriceBasis
    observed_price_basis: ObservedPriceBasis | None
    theoretical_clean_price: Decimal
    theoretical_dirty_price: Decimal
    observed_market_price: Decimal | None
    price_difference: Decimal | None
    percentage_difference: Decimal | None
    yield_used: Decimal
    currency: str
    provenance: ValuationProvenanceResponse
    warnings: list[str]

    @classmethod
    def from_domain(cls, c: MarketPriceComparisonResult) -> "MarketPriceComparisonResponse":
        return cls(
            bond_id=UUID(str(c.bond_id)),
            valuation_date=c.valuation_date,
            settlement_date=c.settlement_date,
            theoretical_price_basis=c.theoretical_price_basis,
            observed_price_basis=c.observed_price_basis,
            theoretical_clean_price=c.theoretical_clean_price,
            theoretical_dirty_price=c.theoretical_dirty_price,
            observed_market_price=c.observed_market_price,
            price_difference=c.price_difference,
            percentage_difference=c.percentage_difference,
            yield_used=c.yield_used,
            currency=c.currency,
            provenance=ValuationProvenanceResponse.from_domain(c.provenance),
            warnings=list(c.warnings),
        )
