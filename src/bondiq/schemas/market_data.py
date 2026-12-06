"""Pydantic v2 API schemas for market data, yield curves, credit spreads, and snapshots."""

from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field

from bondiq.domain.enums import DayCountConvention
from bondiq.market_data.domain import (
    CreditSpreadObservation,
    MarketDataObservation,
    MarketDataSnapshot,
    MarketDataSource,
    ReferenceYieldCurve,
)
from bondiq.market_data.enums import (
    CompoundingConvention,
    CurveConstructionMethod,
    CurveType,
    DataQualityStatus,
    InterpolationMethod,
    SourceType,
    SpreadType,
    TenorUnit,
    ValueUnit,
    YieldSemantics,
)


class MarketDataSourceInput(BaseModel):
    source_name: str = Field(min_length=1, max_length=128)
    source_type: SourceType
    provider: str = Field(min_length=1, max_length=128)
    source_url: str | None = Field(default=None, max_length=512)
    retrieved_at: datetime
    data_timestamp: datetime
    currency: str = Field(min_length=3, max_length=3)
    market: str = Field(min_length=1, max_length=32)
    dataset_version: str = Field(min_length=1, max_length=64)
    description: str = Field(min_length=1, max_length=512)


class MarketDataSourceResponse(MarketDataSourceInput):
    source_id: UUID

    @classmethod
    def from_domain(cls, s: MarketDataSource) -> "MarketDataSourceResponse":
        return cls(
            source_id=UUID(str(s.source_id)),
            source_name=s.source_name,
            source_type=s.source_type,
            provider=s.provider,
            source_url=s.source_url,
            retrieved_at=s.retrieved_at,
            data_timestamp=s.data_timestamp,
            currency=s.currency,
            market=s.market,
            dataset_version=s.dataset_version,
            description=s.description,
        )


class ObservationItemInput(BaseModel):
    instrument_id: str = Field(min_length=1, max_length=64)
    instrument_type: str = Field(min_length=1, max_length=64)
    observation_date: date
    tenor_value: Decimal
    tenor_unit: TenorUnit = TenorUnit.YEARS
    maturity_date: date
    observed_value: Decimal
    unit: ValueUnit
    currency: str = Field(min_length=3, max_length=3)


class IngestObservationsRequest(BaseModel):
    source: MarketDataSourceInput
    observations: list[ObservationItemInput] = Field(min_length=1)
    reference_date: date | None = None
    max_stale_days: int = Field(default=3, ge=0)
    skip_duplicates: bool = False


class MarketDataObservationResponse(BaseModel):
    observation_id: UUID
    source_id: UUID
    dataset_version: str
    instrument_id: str
    instrument_type: str
    observation_date: date
    tenor_years: Decimal
    maturity_date: date
    observed_value: Decimal
    normalized_decimal_value: Decimal
    currency: str
    unit: ValueUnit
    data_timestamp: datetime
    ingestion_timestamp: datetime
    quality_status: DataQualityStatus

    @classmethod
    def from_domain(cls, o: MarketDataObservation) -> "MarketDataObservationResponse":
        return cls(
            observation_id=UUID(str(o.observation_id)),
            source_id=UUID(str(o.source_id)),
            dataset_version=o.dataset_version,
            instrument_id=o.instrument_id,
            instrument_type=o.instrument_type,
            observation_date=o.observation_date,
            tenor_years=o.tenor_years,
            maturity_date=o.maturity_date,
            observed_value=o.observed_value,
            normalized_decimal_value=o.normalized_decimal_value,
            currency=o.currency,
            unit=o.unit,
            data_timestamp=o.data_timestamp,
            ingestion_timestamp=o.ingestion_timestamp,
            quality_status=o.quality_status,
        )


class CreateYieldCurveRequest(BaseModel):
    curve_name: str = Field(min_length=1, max_length=128)
    curve_version: int = Field(default=1, ge=1)
    currency: str = Field(min_length=3, max_length=3)
    market: str = Field(min_length=1, max_length=32)
    curve_type: CurveType
    yield_semantics: YieldSemantics
    valuation_date: date
    source_id: UUID
    observation_ids: list[UUID] = Field(min_length=1)
    construction_method: CurveConstructionMethod
    compounding_convention: CompoundingConvention
    day_count_convention: DayCountConvention


class YieldCurveNodeResponse(BaseModel):
    tenor_years: Decimal
    maturity_date: date
    yield_decimal: Decimal
    observation_id: UUID
    source_id: UUID


class YieldCurveResponse(BaseModel):
    curve_id: UUID
    curve_name: str
    curve_version: int
    currency: str
    market: str
    curve_type: CurveType
    yield_semantics: YieldSemantics
    valuation_date: date
    source_id: UUID
    construction_method: CurveConstructionMethod
    compounding_convention: CompoundingConvention
    day_count_convention: DayCountConvention
    nodes: list[YieldCurveNodeResponse]
    created_at: datetime

    @classmethod
    def from_domain(cls, c: ReferenceYieldCurve) -> "YieldCurveResponse":
        return cls(
            curve_id=UUID(str(c.curve_id)),
            curve_name=c.curve_name,
            curve_version=c.curve_version,
            currency=c.currency,
            market=c.market,
            curve_type=c.curve_type,
            yield_semantics=c.yield_semantics,
            valuation_date=c.valuation_date,
            source_id=UUID(str(c.source_id)),
            construction_method=c.construction_method,
            compounding_convention=c.compounding_convention,
            day_count_convention=c.day_count_convention,
            nodes=[
                YieldCurveNodeResponse(
                    tenor_years=n.tenor_years,
                    maturity_date=n.maturity_date,
                    yield_decimal=n.yield_decimal,
                    observation_id=UUID(str(n.observation_id)),
                    source_id=UUID(str(n.source_id)),
                )
                for n in c.nodes
            ],
            created_at=c.created_at,
        )


class CurveInterpolateResponse(BaseModel):
    curve_id: UUID
    curve_version: int
    yield_semantics: YieldSemantics
    target_tenor_years: Decimal
    yield_decimal: Decimal
    unit: ValueUnit = ValueUnit.DECIMAL_YIELD
    interpolation_method: InterpolationMethod
    allow_extrapolation: bool
    currency: str


class CreateCreditSpreadRequest(BaseModel):
    issuer_or_bond_id: str = Field(min_length=1, max_length=64)
    reference_curve_id: UUID
    observation_date: date
    spread_bps: Decimal
    spread_type: SpreadType
    currency: str = Field(min_length=3, max_length=3)
    source_id: UUID
    data_timestamp: datetime
    quality_status: DataQualityStatus = DataQualityStatus.VALID


class CreditSpreadResponse(BaseModel):
    spread_id: UUID
    issuer_or_bond_id: str
    reference_curve_id: UUID
    observation_date: date
    spread_bps: Decimal
    spread_decimal: Decimal
    spread_type: SpreadType
    currency: str
    source_id: UUID
    data_timestamp: datetime
    quality_status: DataQualityStatus

    @classmethod
    def from_domain(cls, s: CreditSpreadObservation) -> "CreditSpreadResponse":
        return cls(
            spread_id=UUID(str(s.spread_id)),
            issuer_or_bond_id=s.issuer_or_bond_id,
            reference_curve_id=UUID(str(s.reference_curve_id)),
            observation_date=s.observation_date,
            spread_bps=s.spread_bps,
            spread_decimal=s.spread_decimal,
            spread_type=s.spread_type,
            currency=s.currency,
            source_id=UUID(str(s.source_id)),
            data_timestamp=s.data_timestamp,
            quality_status=s.quality_status,
        )


class CreateSnapshotRequest(BaseModel):
    valuation_date: date
    curve_ids: list[UUID] = Field(default_factory=list)
    observation_ids: list[UUID] = Field(default_factory=list)


class MarketDataSnapshotResponse(BaseModel):
    snapshot_id: UUID
    valuation_date: date
    source_ids: list[UUID]
    dataset_versions: list[str]
    curve_ids: list[UUID]
    observation_ids: list[UUID]
    quality_summary: dict[str, int]
    created_at: datetime

    @classmethod
    def from_domain(cls, s: MarketDataSnapshot) -> "MarketDataSnapshotResponse":
        return cls(
            snapshot_id=UUID(str(s.snapshot_id)),
            valuation_date=s.valuation_date,
            source_ids=[UUID(str(x)) for x in s.source_ids],
            dataset_versions=list(s.dataset_versions),
            curve_ids=[UUID(str(x)) for x in s.curve_ids],
            observation_ids=[UUID(str(x)) for x in s.observation_ids],
            quality_summary=s.quality_summary,
            created_at=s.created_at,
        )
