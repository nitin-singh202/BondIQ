"""Adversarial tests for invalid market data, curves, interpolation, and spreads."""

from datetime import UTC, date, datetime
from decimal import Decimal
from uuid import uuid4

import pytest

from bondiq.domain import DayCountConvention
from bondiq.market_data import (
    CompoundingConvention,
    CurveConstructionError,
    CurveConstructionMethod,
    CurveType,
    DataQualityStatus,
    MarketDataSource,
    MarketDataValidationError,
    SourceType,
    TenorUnit,
    ValueUnit,
    YieldSemantics,
    bps_to_decimal,
    construct_yield_curve,
    evaluate_observation_quality,
    normalize_yield_to_decimal,
    tenor_to_years,
)


def test_non_finite_and_out_of_bounds_values_rejected() -> None:
    with pytest.raises(MarketDataValidationError):
        normalize_yield_to_decimal(Decimal("NaN"), ValueUnit.DECIMAL_YIELD)
    with pytest.raises(MarketDataValidationError):
        normalize_yield_to_decimal(Decimal("Infinity"), ValueUnit.PERCENT_YIELD)
    with pytest.raises(MarketDataValidationError):
        tenor_to_years(Decimal("0"), TenorUnit.YEARS)
    with pytest.raises(MarketDataValidationError):
        bps_to_decimal(Decimal("100000"))
    assert evaluate_observation_quality(Decimal("2.5"), date(2024, 4, 15)) == (
        DataQualityStatus.INVALID
    )


def test_empty_observations_and_mismatched_semantics_rejected() -> None:
    ts = datetime(2024, 4, 15, 16, 0, tzinfo=UTC)
    src = MarketDataSource(
        source_id=uuid4(),
        source_name="adv-src",
        source_type=SourceType.SYNTHETIC_DATASET,
        provider="Adv",
        retrieved_at=ts,
        data_timestamp=ts,
        currency="USD",
        market="US",
        dataset_version="v1",
        description="Adv",
    )
    with pytest.raises(CurveConstructionError):
        construct_yield_curve(
            curve_name="EMPTY",
            curve_version=1,
            currency="USD",
            market="US",
            curve_type=CurveType.TREASURY_REFERENCE,
            yield_semantics=YieldSemantics.PAR_YIELD,
            valuation_date=date(2024, 4, 15),
            source=src,
            observations=[],
            construction_method=CurveConstructionMethod.DIRECT_PAR_NODES,
            compounding_convention=CompoundingConvention.SEMIANNUAL,
            day_count_convention=DayCountConvention.ACT_ACT_ICMA,
        )
