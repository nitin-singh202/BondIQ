"""Domain exceptions for BondIQ financial models and calculations."""


class BondDomainError(Exception):
    """Base exception for all financial domain errors."""


class BondValidationError(BondDomainError):
    """Raised when a bond instrument violates financial or structural invariants."""


class UnsupportedConventionError(BondDomainError):
    """Raised when an unknown or unsupported financial convention is requested."""


class InvalidDateRangeError(BondDomainError):
    """Raised when a date interval is invalid (e.g. end_date < start_date)."""


class MissingReferencePeriodError(BondDomainError):
    """Raised when a day-count convention requires reference period context that is missing."""


class ScheduleGenerationError(BondDomainError):
    """Raised when a coupon schedule cannot be deterministically generated."""


class CashFlowGenerationError(BondDomainError):
    """Raised when cash-flow generation encounters inconsistent bond/schedule inputs."""
