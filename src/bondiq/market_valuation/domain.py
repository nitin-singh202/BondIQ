"""Immutable domain models for market-aware bond valuation and provenance."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import Enum
from uuid import UUID

from bondiq.market_data.enums import (
    CompoundingConvention,
    CurveType,
    DataQualityStatus,
    InterpolationMethod,
    SpreadType,
    YieldSemantics,
)


class ObservedPriceBasis(str, Enum):
    """Price basis for comparing theoretical valuation against an observed market price."""

    CLEAN = "CLEAN"
    DIRTY = "DIRTY"


class ValuationClassification(str, Enum):
    """Machine-readable methodology classification for market-aware valuations."""

    INDICATIVE_PAR_YIELD_PROXY = "INDICATIVE_PAR_YIELD_PROXY"
    INDICATIVE_ADDITIVE_SPREAD_PROXY = "INDICATIVE_ADDITIVE_SPREAD_PROXY"
    DIRECT_NOMINAL_REFERENCE_YIELD = "DIRECT_NOMINAL_REFERENCE_YIELD"


@dataclass(frozen=True, slots=True)
class MarketValuationRequest:
    """Explicit request parameters for market-aware bond valuation or yield resolution."""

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


@dataclass(frozen=True, slots=True)
class ValuationProvenance:
    """Complete traceability metadata for a market-aware valuation."""

    curve_id: UUID | str
    curve_name: str
    curve_version: int
    curve_valuation_date: date
    yield_semantics: YieldSemantics
    compounding_convention: CompoundingConvention
    interpolation_method: InterpolationMethod
    source_id: UUID | str
    observation_ids: tuple[UUID | str, ...]
    snapshot_id: UUID | str | None
    spread_id: UUID | str | None
    spread_type: SpreadType | None
    selection_reason: str


@dataclass(frozen=True, slots=True)
class ResolvedMarketYield:
    """Resolved market reference yield and provenance before deterministic pricing."""

    bond_id: UUID | str
    reference_curve_id: UUID | str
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
    source_observation_ids: tuple[UUID | str, ...]
    snapshot_id: UUID | str | None
    data_quality_status: DataQualityStatus
    currency: str
    provenance: ValuationProvenance
    valuation_classification: ValuationClassification
    warnings: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class MarketAwareValuationResult:
    """Complete market-aware bond valuation, risk analytics, and provenance."""

    bond_id: UUID | str
    valuation_date: date
    settlement_date: date
    snapshot_id: UUID | str | None
    resolved_market_yield: ResolvedMarketYield
    pricing_yield: Decimal
    clean_price: Decimal
    dirty_price: Decimal
    accrued_interest: Decimal
    currency: str
    macaulay_duration: Decimal
    modified_duration: Decimal
    convexity: Decimal
    dv01: Decimal
    provenance: ValuationProvenance
    valuation_classification: ValuationClassification
    warnings: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class MarketPriceComparisonResult:
    """Comparison between theoretical market-aware valuation and an observed price."""

    bond_id: UUID | str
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
    provenance: ValuationProvenance
    warnings: tuple[str, ...] = ()
