"""Immutable domain models for market data, yield curves, spreads, and snapshots."""

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from bondiq.domain.bond import SUPPORTED_CURRENCIES
from bondiq.domain.enums import DayCountConvention
from bondiq.market_data.enums import (
    CompoundingConvention,
    CurveConstructionMethod,
    CurveType,
    DataQualityStatus,
    SourceType,
    SpreadType,
    ValueUnit,
    YieldSemantics,
)
from bondiq.market_data.exceptions import MarketDataValidationError


def _require_non_empty(value: str, field_name: str) -> str:
    if not value or not value.strip():
        raise MarketDataValidationError(f"{field_name} must not be empty")
    return value.strip()


def _require_finite_decimal(value: object, field_name: str) -> Decimal:
    if isinstance(value, bool) or not isinstance(value, Decimal):
        raise MarketDataValidationError(
            f"{field_name} must be a Decimal, got {type(value).__name__}"
        )
    if not value.is_finite():
        raise MarketDataValidationError(f"{field_name} must be finite, got {value}")
    return value


def _require_currency(currency: str) -> str:
    norm = currency.strip().upper() if currency else ""
    if norm not in SUPPORTED_CURRENCIES:
        raise MarketDataValidationError(
            f"Unsupported currency '{currency}'. Supported: {sorted(SUPPORTED_CURRENCIES)}"
        )
    return norm


@dataclass(frozen=True, slots=True)
class MarketDataSource:
    """Provenance metadata for a market data provider/dataset."""

    source_id: UUID | str
    source_name: str
    source_type: SourceType
    provider: str
    retrieved_at: datetime
    data_timestamp: datetime
    currency: str
    market: str
    dataset_version: str
    description: str
    source_url: str | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "source_name", _require_non_empty(self.source_name, "source_name"))
        object.__setattr__(self, "provider", _require_non_empty(self.provider, "provider"))
        object.__setattr__(self, "market", _require_non_empty(self.market, "market").upper())
        object.__setattr__(
            self, "dataset_version", _require_non_empty(self.dataset_version, "dataset_version")
        )
        object.__setattr__(self, "currency", _require_currency(self.currency))


@dataclass(frozen=True, slots=True)
class MarketDataObservation:
    """Normalized market data observation with provenance and quality status."""

    observation_id: UUID | str
    instrument_id: str
    instrument_type: str
    observation_date: date
    tenor_years: Decimal
    maturity_date: date
    observed_value: Decimal
    normalized_decimal_value: Decimal
    currency: str
    unit: ValueUnit
    source_id: UUID | str
    data_timestamp: datetime
    ingestion_timestamp: datetime
    quality_status: DataQualityStatus
    dataset_version: str

    def __post_init__(self) -> None:
        object.__setattr__(
            self, "instrument_id", _require_non_empty(self.instrument_id, "instrument_id")
        )
        object.__setattr__(
            self, "instrument_type", _require_non_empty(self.instrument_type, "instrument_type")
        )
        object.__setattr__(self, "currency", _require_currency(self.currency))
        tenor = _require_finite_decimal(self.tenor_years, "tenor_years")
        if tenor <= Decimal("0"):
            raise MarketDataValidationError(f"tenor_years must be > 0, got {tenor}")
        _require_finite_decimal(self.observed_value, "observed_value")
        _require_finite_decimal(self.normalized_decimal_value, "normalized_decimal_value")
        if self.maturity_date <= self.observation_date:
            raise MarketDataValidationError(
                f"maturity_date ({self.maturity_date}) must follow "
                f"observation_date ({self.observation_date})"
            )


@dataclass(frozen=True, slots=True)
class YieldCurveNode:
    """Single node on a constructed reference yield curve."""

    tenor_years: Decimal
    maturity_date: date
    yield_decimal: Decimal
    observation_id: UUID | str
    source_id: UUID | str


@dataclass(frozen=True, slots=True)
class ReferenceYieldCurve:
    """Immutable reference yield curve constructed from validated observations."""

    curve_id: UUID | str
    curve_name: str
    curve_version: int
    currency: str
    market: str
    curve_type: CurveType
    yield_semantics: YieldSemantics
    valuation_date: date
    source_id: UUID | str
    construction_method: CurveConstructionMethod
    compounding_convention: CompoundingConvention
    day_count_convention: DayCountConvention
    nodes: tuple[YieldCurveNode, ...]
    created_at: datetime


@dataclass(frozen=True, slots=True)
class CreditSpreadObservation:
    """Credit spread observation in basis points and decimal yield equivalent."""

    spread_id: UUID | str
    issuer_or_bond_id: str
    reference_curve_id: UUID | str
    observation_date: date
    spread_bps: Decimal
    spread_decimal: Decimal
    spread_type: SpreadType
    currency: str
    source_id: UUID | str
    data_timestamp: datetime
    quality_status: DataQualityStatus

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "issuer_or_bond_id",
            _require_non_empty(self.issuer_or_bond_id, "issuer_or_bond_id"),
        )
        object.__setattr__(self, "currency", _require_currency(self.currency))
        _require_finite_decimal(self.spread_bps, "spread_bps")
        _require_finite_decimal(self.spread_decimal, "spread_decimal")


@dataclass(frozen=True, slots=True)
class MarketDataSnapshot:
    """Immutable historical market data snapshot for reproducible valuation inputs."""

    snapshot_id: UUID | str
    valuation_date: date
    source_ids: tuple[UUID | str, ...]
    dataset_versions: tuple[str, ...]
    curve_ids: tuple[UUID | str, ...]
    observation_ids: tuple[UUID | str, ...]
    quality_summary: dict[str, int]
    created_at: datetime


@dataclass(frozen=True, slots=True)
class BondCurveMappingResult:
    """Transparent result of mapping a bond to a reference yield curve."""

    bond_id: UUID | str
    curve_id: UUID | str
    curve_name: str
    curve_version: int
    currency: str
    market: str
    curve_type: CurveType
    valuation_date: date
    selection_reason: str


@dataclass(frozen=True, slots=True)
class MarketReferenceYieldResult:
    """Explicit market-derived reference yield input for the pricing engine."""

    bond_id: UUID | str
    valuation_date: date
    curve_id: UUID | str
    curve_version: int
    yield_semantics: YieldSemantics
    maturity_tenor_years: Decimal
    reference_yield_decimal: Decimal
    spread_bps: Decimal | None
    spread_decimal: Decimal | None
    spread_type: SpreadType | None
    all_in_yield_decimal: Decimal
    currency: str
    mapping_reason: str
    snapshot_id: UUID | str | None = None
