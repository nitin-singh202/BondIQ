"""Quantitative analytics, scenario analysis, sensitivity, and batch pricing."""

from bondiq.analytics.batch_service import price_bond_batch
from bondiq.analytics.domain import (
    BatchPricingItemRequest,
    BatchPricingItemResult,
    BatchPricingResult,
    ScenarioAnalysisResult,
    ScenarioValuationItem,
    SensitivityPoint,
    SensitivityProfileResult,
    YieldShiftScenario,
)
from bondiq.analytics.exceptions import (
    AnalyticsError,
    BatchPricingError,
    ScenarioValidationError,
    SensitivityValidationError,
    UnsupportedAnalyticsInputError,
)
from bondiq.analytics.performance import (
    DEFAULT_CACHE_MAXSIZE,
    DEFAULT_MAX_BATCH_SIZE,
    clear_analytics_caches,
    get_analytics_cache_stats,
    get_cached_cash_flows,
    get_cached_schedule,
    get_cached_schedule_and_cash_flows,
    vectorized_dirty_prices,
)
from bondiq.analytics.scenario_service import (
    DEFAULT_SCENARIO_SHIFTS_BPS,
    default_yield_shift_scenarios,
    run_scenario_analysis,
)
from bondiq.analytics.sensitivity_service import (
    DEFAULT_MAX_SENSITIVITY_POINTS,
    build_sensitivity_shifts,
    compute_price_yield_sensitivity,
)

__all__ = [
    "AnalyticsError",
    "BatchPricingError",
    "BatchPricingItemRequest",
    "BatchPricingItemResult",
    "BatchPricingResult",
    "DEFAULT_CACHE_MAXSIZE",
    "DEFAULT_MAX_BATCH_SIZE",
    "DEFAULT_MAX_SENSITIVITY_POINTS",
    "DEFAULT_SCENARIO_SHIFTS_BPS",
    "ScenarioAnalysisResult",
    "ScenarioValidationError",
    "ScenarioValuationItem",
    "SensitivityPoint",
    "SensitivityProfileResult",
    "SensitivityValidationError",
    "UnsupportedAnalyticsInputError",
    "YieldShiftScenario",
    "build_sensitivity_shifts",
    "clear_analytics_caches",
    "compute_price_yield_sensitivity",
    "default_yield_shift_scenarios",
    "get_analytics_cache_stats",
    "get_cached_cash_flows",
    "get_cached_schedule",
    "get_cached_schedule_and_cash_flows",
    "price_bond_batch",
    "run_scenario_analysis",
    "vectorized_dirty_prices",
]
