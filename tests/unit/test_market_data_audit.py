"""Focused integrity audit tests for staleness, future dates, curve semantics, and spreads."""

from datetime import UTC, date, datetime
from decimal import Decimal
from uuid import uuid4

import pytest

from bondiq.domain import BondInstrument, CouponFrequency, DayCountConvention
from bondiq.market_data import (
    CompoundingConvention,
    CurveConstructionMethod,
    CurveMappingError,
    CurveType,
    DataQualityStatus,
    InterpolationMethod,
    MarketDataObservation,
    MarketDataSource,
    MarketDataValidationError,
    SourceType,
    SpreadType,
    ValueUnit,
    YieldSemantics,
    bps_to_decimal,
    construct_yield_curve,
    create_credit_spread_observation,
    evaluate_observation_quality,
    interpolate_yield,
    resolve_market_reference_yield,
)


def _source(currency: str = "USD") -> MarketDataSource:
    ts = datetime(2020, 6, 15, 16, 0, tzinfo=UTC)
    return MarketDataSource(
        source_id=uuid4(),
        source_name="audit-src",
        source_type=SourceType.SYNTHETIC_DATASET,
        provider="Audit",
        retrieved_at=ts,
        data_timestamp=ts,
        currency=currency,
        market="US",
        dataset_version="v1",
        description="Audit",
    )


def test_staleness_boundaries_historical_and_future_dated_observations() -> None:
    y = Decimal("0.045")
    # Historical observation evaluated at historical reference_date -> VALID (not compared to today)
    assert (
        evaluate_observation_quality(
            y, date(2020, 6, 15), reference_date=date(2020, 6, 15), max_stale_days=3
        )
        == DataQualityStatus.VALID
    )
    # Exact staleness boundary (age == 3 days) -> VALID
    assert (
        evaluate_observation_quality(
            y, date(2020, 6, 12), reference_date=date(2020, 6, 15), max_stale_days=3
        )
        == DataQualityStatus.VALID
    )
    # One day past staleness threshold (age == 4 days) -> STALE
    assert (
        evaluate_observation_quality(
            y, date(2020, 6, 11), reference_date=date(2020, 6, 15), max_stale_days=3
        )
        == DataQualityStatus.STALE
    )
    # Future-dated observation relative to reference_date -> INVALID
    assert (
        evaluate_observation_quality(
            y, date(2020, 6, 16), reference_date=date(2020, 6, 15), max_stale_days=3
        )
        == DataQualityStatus.INVALID
    )


def test_zero_rate_continuous_interpolation_and_negative_credit_spreads() -> None:
    src = _source()
    ts = src.data_timestamp
    obs1 = MarketDataObservation(
        observation_id=uuid4(),
        instrument_id="Z1",
        instrument_type="ZERO",
        observation_date=date(2020, 6, 15),
        tenor_years=Decimal("1"),
        maturity_date=date(2021, 6, 15),
        observed_value=Decimal("0.04"),
        normalized_decimal_value=Decimal("0.04"),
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
        instrument_id="Z2",
        instrument_type="ZERO",
        observation_date=date(2020, 6, 15),
        tenor_years=Decimal("2"),
        maturity_date=date(2022, 6, 15),
        observed_value=Decimal("0.05"),
        normalized_decimal_value=Decimal("0.05"),
        currency="USD",
        unit=ValueUnit.DECIMAL_YIELD,
        source_id=src.source_id,
        data_timestamp=ts,
        ingestion_timestamp=ts,
        quality_status=DataQualityStatus.VALID,
        dataset_version="v1",
    )
    zero_curve = construct_yield_curve(
        curve_name="ZERO-CONT",
        curve_version=1,
        currency="USD",
        market="US",
        curve_type=CurveType.TREASURY_REFERENCE,
        yield_semantics=YieldSemantics.ZERO_RATE,
        valuation_date=date(2020, 6, 15),
        source=src,
        observations=[obs1, obs2],
        construction_method=CurveConstructionMethod.DIRECT_ZERO_NODES,
        compounding_convention=CompoundingConvention.CONTINUOUS,
        day_count_convention=DayCountConvention.ACT_365_FIXED,
    )
    # At t=1.5: (0.04*1 + 0.05*2)/2 / 1.5 = 0.07 / 1.5
    expected_cont = (Decimal("0.04") + Decimal("0.10")) / Decimal("2") / Decimal("1.5")
    assert (
        interpolate_yield(
            zero_curve, Decimal("1.5"), method=InterpolationMethod.LINEAR_CONTINUOUS_ZERO
        )
        == expected_cont
    )

    # Negative spread within policy (-25 bps -> -0.0025)
    assert bps_to_decimal(Decimal("-25")) == Decimal("-0.0025")
    with pytest.raises(MarketDataValidationError, match="outside valid bounds"):
        bps_to_decimal(Decimal("-6000"))

    # Stale spread rejected in resolve_market_reference_yield
    stale_spread = create_credit_spread_observation(
        issuer_or_bond_id="CORP-STALE",
        reference_curve=zero_curve,
        observation_date=date(2020, 6, 15),
        spread_bps=Decimal("-25"),
        spread_type=SpreadType.I_SPREAD,
        currency="USD",
        source_id=src.source_id,
        data_timestamp=ts,
        quality_status=DataQualityStatus.STALE,
    )
    bond = BondInstrument(
        bond_id=uuid4(),
        name="Audit Corp Bond",
        currency="USD",
        face_value=Decimal("1000"),
        coupon_rate=Decimal("0.05"),
        coupon_frequency=CouponFrequency.SEMIANNUAL,
        issue_date=date(2020, 6, 15),
        maturity_date=date(2022, 6, 15),
        day_count_convention=DayCountConvention.ACT_365_FIXED,
    )
    with pytest.raises(CurveMappingError, match="non-VALID status"):
        resolve_market_reference_yield(bond, date(2020, 6, 15), [zero_curve], spread=stale_spread)
