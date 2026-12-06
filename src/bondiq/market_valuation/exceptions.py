"""Domain exceptions for market-aware bond valuation and replay."""

from bondiq.domain.exceptions import BondDomainError


class MarketValuationError(BondDomainError):
    """Base exception for market-aware valuation orchestration errors."""


class ReferenceYieldResolutionError(MarketValuationError):
    """Raised when a market reference yield cannot be resolved for a bond."""


class IncompatibleMarketConventionError(MarketValuationError):
    """Raised when curve, spread, and pricing conventions are incompatible."""


class HistoricalReplayError(MarketValuationError):
    """Raised when a historical snapshot replay cannot be deterministically reproduced."""


class PriceComparisonError(MarketValuationError):
    """Raised when an observed market price comparison is invalid."""
