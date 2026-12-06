"""Domain exceptions for BondIQ deterministic pricing and risk analytics."""

from bondiq.domain.exceptions import BondDomainError


class PricingError(BondDomainError):
    """Base exception for pricing and risk analytics errors."""


class InvalidSettlementDateError(PricingError):
    """Raised when settlement_date is outside [issue_date, maturity_date)."""


class InvalidYieldError(PricingError):
    """Raised when an annual yield violates compounding domain constraints."""


class YieldSolverError(PricingError):
    """Raised when the YTM root-finder cannot bracket or converge to a valid yield."""
