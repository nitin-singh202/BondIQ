"""Deterministic bond pricing and risk analytics package."""

from bondiq.pricing.accrued_interest import calculate_accrued_interest
from bondiq.pricing.convexity import calculate_convexity
from bondiq.pricing.duration import calculate_duration
from bondiq.pricing.dv01 import calculate_bond_analytics, calculate_dv01, calculate_risk_metrics
from bondiq.pricing.exceptions import (
    InvalidSettlementDateError,
    InvalidYieldError,
    PricingError,
    YieldSolverError,
)
from bondiq.pricing.pricer import price_bond
from bondiq.pricing.result import (
    AccruedInterestResult,
    BondAnalyticsResult,
    PriceResult,
    RiskMetricsResult,
    YieldSolveResult,
)
from bondiq.pricing.yield_solver import solve_ytm

__all__ = [
    "AccruedInterestResult",
    "BondAnalyticsResult",
    "InvalidSettlementDateError",
    "InvalidYieldError",
    "PriceResult",
    "PricingError",
    "RiskMetricsResult",
    "YieldSolveResult",
    "YieldSolverError",
    "calculate_accrued_interest",
    "calculate_bond_analytics",
    "calculate_convexity",
    "calculate_duration",
    "calculate_dv01",
    "calculate_risk_metrics",
    "price_bond",
    "solve_ytm",
]
