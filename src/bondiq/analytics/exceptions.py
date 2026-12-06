"""Domain exceptions for Milestone 6 quantitative analytics and batch pricing."""

from bondiq.domain.exceptions import BondDomainError


class AnalyticsError(BondDomainError):
    """Base exception for quantitative analytics, scenario, and batch pricing errors."""


class ScenarioValidationError(AnalyticsError):
    """Raised when scenario definitions or scenario inputs are invalid."""


class SensitivityValidationError(AnalyticsError):
    """Raised when price-yield sensitivity parameters are invalid."""


class BatchPricingError(AnalyticsError):
    """Raised when batch pricing request-level constraints (e.g. size limits) fail."""


class UnsupportedAnalyticsInputError(AnalyticsError):
    """Raised when an analytics operation receives unsupported or non-finite inputs."""
