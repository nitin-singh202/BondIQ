"""Enumerations for market data provenance, quality, curves, and spreads."""

from enum import Enum


class SourceType(str, Enum):
    """Origin classification of a market data source."""

    OFFICIAL_GOVERNMENT = "OFFICIAL_GOVERNMENT"
    CENTRAL_BANK = "CENTRAL_BANK"
    PUBLIC_DATASET = "PUBLIC_DATASET"
    SYNTHETIC_DATASET = "SYNTHETIC_DATASET"
    MANUAL = "MANUAL"


class DataQualityStatus(str, Enum):
    """Validation and staleness status of a market observation or spread."""

    VALID = "VALID"
    SUSPECT = "SUSPECT"
    INVALID = "INVALID"
    STALE = "STALE"


class ValueUnit(str, Enum):
    """Explicit unit of a market observation."""

    DECIMAL_YIELD = "DECIMAL_YIELD"
    PERCENT_YIELD = "PERCENT_YIELD"
    BASIS_POINTS = "BASIS_POINTS"


class TenorUnit(str, Enum):
    """Explicit unit for tenor representation."""

    YEARS = "YEARS"
    MONTHS = "MONTHS"


class CurveType(str, Enum):
    """Classification of a reference yield curve."""

    GOVERNMENT_BENCHMARK = "GOVERNMENT_BENCHMARK"
    TREASURY_REFERENCE = "TREASURY_REFERENCE"
    RISK_FREE_REFERENCE = "RISK_FREE_REFERENCE"


class YieldSemantics(str, Enum):
    """Financial meaning of yields stored on a curve."""

    PAR_YIELD = "PAR_YIELD"
    ZERO_RATE = "ZERO_RATE"
    SPOT_RATE = "SPOT_RATE"


class CompoundingConvention(str, Enum):
    """Compounding convention for curve yields."""

    SEMIANNUAL = "SEMIANNUAL"
    ANNUAL = "ANNUAL"
    CONTINUOUS = "CONTINUOUS"


class CurveConstructionMethod(str, Enum):
    """Method used to construct curve nodes."""

    DIRECT_PAR_NODES = "DIRECT_PAR_NODES"
    DIRECT_ZERO_NODES = "DIRECT_ZERO_NODES"


class InterpolationMethod(str, Enum):
    """Supported yield curve interpolation methods."""

    LINEAR = "LINEAR"
    LINEAR_CONTINUOUS_ZERO = "LINEAR_CONTINUOUS_ZERO"


class SpreadType(str, Enum):
    """Explicit credit spread conventions."""

    Z_SPREAD = "Z_SPREAD"
    I_SPREAD = "I_SPREAD"
    G_SPREAD = "G_SPREAD"
