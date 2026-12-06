"""Hypothesis property-based tests for market data normalization and interpolation."""

from datetime import UTC, date, datetime
from decimal import Decimal
from uuid import uuid4

from hypothesis import given
from hypothesis import strategies as st

from bondiq.domain import DayCountConvention
from bondiq.market_data import (
    CompoundingConvention,
    CurveConstructionMethod,
    CurveType,
    DataQualityStatus,
    MarketDataObservation,
    MarketDataSource,
    SourceType,
    ValueUnit,
    YieldSemantics,
    bps_to_decimal,
    construct_yield_curve,
    interpolate_yield,
    normalize_yield_to_decimal,
)


@given(pct=st.decimals(min_value=Decimal("-10"), max_value=Decimal("50"), places=4))
def test_percent_and_bps_normalization_invariants(pct: Decimal) -> None:
    assert normalize_yield_to_decimal(pct, ValueUnit.PERCENT_YIELD) == pct / Decimal("100")
    assert bps_to_decimal(pct) == pct * Decimal("0.0001")


@given(
    y1=st.decimals(min_value=Decimal("-0.05"), max_value=Decimal("0.20"), places=4),
    y2=st.decimals(min_value=Decimal("-0.05"), max_value=Decimal("0.20"), places=4),
    alpha=st.decimals(min_value=Decimal("0"), max_value=Decimal("1"), places=4),
)
def test_linear_interpolation_bounded_by_adjacent_nodes(
    y1: Decimal, y2: Decimal, alpha: Decimal
) -> None:
    ts = datetime(2024, 4, 15, 16, 0, tzinfo=UTC)
    src = MarketDataSource(
        source_id=uuid4(),
        source_name="prop-src",
        source_type=SourceType.SYNTHETIC_DATASET,
        provider="Prop",
        retrieved_at=ts,
        data_timestamp=ts,
        currency="USD",
        market="US",
        dataset_version="v1",
        description="Prop",
    )
    obs1 = MarketDataObservation(
        observation_id=uuid4(),
        instrument_id="N1",
        instrument_type="NOTE",
        observation_date=date(2024, 4, 15),
        tenor_years=Decimal("1"),
        maturity_date=date(2025, 4, 15),
        observed_value=y1,
        normalized_decimal_value=y1,
        currency="USD",
        unit=ValueUnit.DECIMAL_YIELD,
        source_id=src.source_id,
        data_timestamp=ts,
        ingestion_timestamp=ts,
        quality_status=DataQualityStatus.VALID,
        dataset_version="v1",
    )
    obs2 = MarketDataObservation(
        observation_id=uuid4(),
        instrument_id="N2",
        instrument_type="NOTE",
        observation_date=date(2024, 4, 15),
        tenor_years=Decimal("3"),
        maturity_date=date(2027, 4, 15),
        observed_value=y2,
        normalized_decimal_value=y2,
        currency="USD",
        unit=ValueUnit.DECIMAL_YIELD,
        source_id=src.source_id,
        data_timestamp=ts,
        ingestion_timestamp=ts,
        quality_status=DataQualityStatus.VALID,
        dataset_version="v1",
    )
    curve = construct_yield_curve(
        curve_name="PROP",
        curve_version=1,
        currency="USD",
        market="US",
        curve_type=CurveType.TREASURY_REFERENCE,
        yield_semantics=YieldSemantics.PAR_YIELD,
        valuation_date=date(2024, 4, 15),
        source=src,
        observations=[obs1, obs2],
        construction_method=CurveConstructionMethod.DIRECT_PAR_NODES,
        compounding_convention=CompoundingConvention.SEMIANNUAL,
        day_count_convention=DayCountConvention.ACT_ACT_ICMA,
    )
    t = Decimal("1") + alpha * Decimal("2")
    y_interp = interpolate_yield(curve, t)
    assert min(y1, y2) <= y_interp <= max(y1, y2)
