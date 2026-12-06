"""Domain exceptions for BondIQ market data and yield curve infrastructure."""

from bondiq.domain.exceptions import BondDomainError


class MarketDataError(BondDomainError):
    """Base exception for market data, curve, spread, and snapshot errors."""


class MarketDataValidationError(MarketDataError):
    """Raised when market data source or observation inputs fail validation."""


class DuplicateObservationError(MarketDataError):
    """Raised when a duplicate observation conflicts with existing records."""


class CurveConstructionError(MarketDataError):
    """Raised when a yield curve cannot be deterministically constructed."""


class InterpolationError(MarketDataError):
    """Raised when yield interpolation or extrapolation violates curve policy."""


class CurveMappingError(MarketDataError):
    """Raised when a bond cannot be safely mapped to a reference yield curve."""


class SnapshotError(MarketDataError):
    """Raised when a market data snapshot is invalid or missing."""
