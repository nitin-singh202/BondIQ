"""Domain models for scenario analysis, sensitivity profiles, and batch pricing."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Literal
from uuid import UUID

from bondiq.analytics.exceptions import ScenarioValidationError, UnsupportedAnalyticsInputError
from bondiq.domain import BondInstrument
from bondiq.pricing.result import PriceResult, RiskMetricsResult


def validate_finite_decimal(value: object, field_name: str) -> Decimal:
    """Validate that a value is a finite Decimal (rejecting bool, float, NaN, Inf)."""
    if isinstance(value, bool) or not isinstance(value, Decimal):
        raise UnsupportedAnalyticsInputError(
            f"{field_name} must be a Decimal, got {type(value).__name__}"
        )
    if not value.is_finite():
        raise UnsupportedAnalyticsInputError(f"{field_name} must be finite, got {value}")
    return value


@dataclass(frozen=True, slots=True)
class YieldShiftScenario:
    """Deterministic parallel yield shift scenario definition."""

    scenario_id: str
    shift_bps: Decimal
    label: str | None = None

    def __post_init__(self) -> None:
        if not self.scenario_id or not self.scenario_id.strip():
            raise ScenarioValidationError("scenario_id must be a non-empty string")
        validate_finite_decimal(self.shift_bps, "shift_bps")


@dataclass(frozen=True, slots=True)
class ScenarioValuationItem:
    """Repriced scenario result alongside duration/convexity analytical approximations."""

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


@dataclass(frozen=True, slots=True)
class ScenarioAnalysisResult:
    """Complete parallel yield-shift scenario analysis for a single bond."""

    bond_id: UUID | str
    settlement_date: date
    currency: str
    base_yield: Decimal
    base_dirty_price: Decimal
    base_clean_price: Decimal
    base_accrued_interest: Decimal
    modified_duration: Decimal
    convexity: Decimal
    dv01: Decimal
    scenarios: tuple[ScenarioValuationItem, ...]


@dataclass(frozen=True, slots=True)
class SensitivityPoint:
    """Single point on a price-yield sensitivity grid."""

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


@dataclass(frozen=True, slots=True)
class SensitivityProfileResult:
    """Price-yield sensitivity profile around a central yield."""

    bond_id: UUID | str
    settlement_date: date
    currency: str
    base_yield: Decimal
    base_dirty_price: Decimal
    base_clean_price: Decimal
    base_accrued_interest: Decimal
    modified_duration: Decimal
    convexity: Decimal
    dv01: Decimal
    points: tuple[SensitivityPoint, ...]


@dataclass(frozen=True, slots=True)
class BatchPricingItemRequest:
    """Single item in a deterministic batch bond-pricing request."""

    item_id: str
    bond: BondInstrument
    settlement_date: date
    annual_yield: Decimal
    include_risk_metrics: bool = False


@dataclass(frozen=True, slots=True)
class BatchPricingItemResult:
    """Per-item outcome in a batch pricing response with isolated error reporting."""

    index: int
    item_id: str
    bond_id: UUID | str
    status: Literal["success", "error"]
    price: PriceResult | None = None
    risk: RiskMetricsResult | None = None
    error_code: str | None = None
    error_message: str | None = None


@dataclass(frozen=True, slots=True)
class BatchPricingResult:
    """Ordered batch pricing result with summary counts and timing."""

    total_items: int
    succeeded_count: int
    failed_count: int
    elapsed_ms: float
    items: tuple[BatchPricingItemResult, ...]
