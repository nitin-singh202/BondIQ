"""Unit tests for market data ingestion, curves, interpolation, spreads, and mapping."""

from datetime import UTC, date, datetime
from decimal import Decimal
from uuid import uuid4

import pytest

from bondiq.domain import BondInstrument, CouponFrequency, DayCountConvention
from bondiq.market_data import (
    CompoundingConvention,
    CurveConstructionError,
    CurveConstructionMethod,
    CurveMappingError,
    CurveType,
    DataQualityStatus,
    DuplicateObservationError,
    InterpolationError,
    InterpolationMethod,
    MarketDataSource,
    SourceType,
    SpreadType,
    TenorUnit,
    ValueUnit,
    YieldSemantics,
    bps_to_decimal,
    construct_yield_curve,
    create_credit_spread_observation,
    interpolate_yield,
    normalize_yield_to_decimal,
    prepare_observations_for_ingestion,
    resolve_market_reference_yield,
    tenor_to_years,
)
from bondiq.pricing import price_bond


def _source() -> MarketDataSource:
    ts = datetime(2024, 4, 15, 16, 0, tzinfo=UTC)
    return MarketDataSource(
        source_id=uuid4(),
        source_name="unit-synthetic-ust",
        source_type=SourceType.SYNTHETIC_DATASET,
        provider="BondIQ Test",
        retrieved_at=ts,
        data_timestamp=ts,
        currency="USD",
        market="US",
        dataset_version="v1",
        description="Synthetic test fixture",
    )


def _raw_obs() -> list[dict[str, object]]:
    return [
        {
            "instrument_id": "UST-2Y",
            "instrument_type": "TREASURY_PAR_NOTE",
            "observation_date": date(2024, 4, 15),
            "tenor_value": Decimal("2"),
            "tenor_unit": TenorUnit.YEARS.value,
            "maturity_date": date(2026, 4, 15),
            "observed_value": Decimal("4.80"),
            "unit": ValueUnit.PERCENT_YIELD.value,
            "currency": "USD",
        },
        {
            "instrument_id": "UST-1Y",
            "instrument_type": "TREASURY_PAR_NOTE",
            "observation_date": date(2024, 4, 15),
            "tenor_value": Decimal("12"),
            "tenor_unit": TenorUnit.MONTHS.value,
            "maturity_date": date(2025, 4, 15),
            "observed_value": Decimal("5.00"),
            "unit": ValueUnit.PERCENT_YIELD.value,
            "currency": "USD",
        },
    ]


def test_unit_normalization_and_ingestion_idempotency() -> None:
    assert normalize_yield_to_decimal(Decimal("5.25"), ValueUnit.PERCENT_YIELD) == Decimal("0.0525")
    assert normalize_yield_to_decimal(Decimal("125"), ValueUnit.BASIS_POINTS) == Decimal("0.0125")
    assert tenor_to_years(Decimal("6"), TenorUnit.MONTHS) == Decimal("0.5")

    src = _source()
    obs = prepare_observations_for_ingestion(src, _raw_obs(), reference_date=date(2024, 4, 15))
    assert len(obs) == 2
    assert all(o.quality_status == DataQualityStatus.VALID for o in obs)

    # Duplicate raises when reject_duplicates=True
    with pytest.raises(DuplicateObservationError):
        prepare_observations_for_ingestion(src, [_raw_obs()[0], _raw_obs()[0]])

    # Idempotent skip when reject_duplicates=False
    deduped = prepare_observations_for_ingestion(
        src, [_raw_obs()[0], _raw_obs()[0]], reject_duplicates=False
    )
    assert len(deduped) == 1


def test_stale_and_invalid_observations_rejected_from_curve_construction() -> None:
    src = _source()
    stale_obs = prepare_observations_for_ingestion(
        src, _raw_obs(), reference_date=date(2024, 4, 30), max_stale_days=3
    )
    assert all(o.quality_status == DataQualityStatus.STALE for o in stale_obs)

    with pytest.raises(CurveConstructionError, match="non-VALID status"):
        construct_yield_curve(
            curve_name="UST-PAR",
            curve_version=1,
            currency="USD",
            market="US",
            curve_type=CurveType.TREASURY_REFERENCE,
            yield_semantics=YieldSemantics.PAR_YIELD,
            valuation_date=date(2024, 4, 15),
            source=src,
            observations=stale_obs,
            construction_method=CurveConstructionMethod.DIRECT_PAR_NODES,
            compounding_convention=CompoundingConvention.SEMIANNUAL,
            day_count_convention=DayCountConvention.ACT_ACT_ICMA,
        )


def test_curve_sorting_interpolation_and_extrapolation_policy() -> None:
    src = _source()
    obs = prepare_observations_for_ingestion(src, _raw_obs())  # 2Y first, 1Y second
    curve = construct_yield_curve(
        curve_name="UST-PAR",
        curve_version=1,
        currency="USD",
        market="US",
        curve_type=CurveType.TREASURY_REFERENCE,
        yield_semantics=YieldSemantics.PAR_YIELD,
        valuation_date=date(2024, 4, 15),
        source=src,
        observations=obs,
        construction_method=CurveConstructionMethod.DIRECT_PAR_NODES,
        compounding_convention=CompoundingConvention.SEMIANNUAL,
        day_count_convention=DayCountConvention.ACT_ACT_ICMA,
    )
    # Nodes sorted ascending by maturity
    assert [n.tenor_years for n in curve.nodes] == [Decimal("1"), Decimal("2")]
    # Exact node lookup
    assert interpolate_yield(curve, Decimal("1")) == Decimal("0.05")
    # Midpoint linear interpolation: (0.05 + 0.048) / 2 = 0.049
    assert interpolate_yield(curve, Decimal("1.5")) == Decimal("0.049")

    # Extrapolation disabled by default
    with pytest.raises(InterpolationError, match="extrapolation is disabled"):
        interpolate_yield(curve, Decimal("3"))
    # Explicit extrapolation allowed
    assert interpolate_yield(curve, Decimal("3"), allow_extrapolation=True) == Decimal("0.048")
    assert interpolate_yield(curve, Decimal("0.5"), allow_extrapolation=True) == Decimal("0.05")

    # Continuous zero interpolation rejected on PAR_YIELD curve
    with pytest.raises(InterpolationError, match="PAR_YIELD"):
        interpolate_yield(
            curve, Decimal("1.5"), method=InterpolationMethod.LINEAR_CONTINUOUS_ZERO
        )


def test_credit_spread_mapping_and_pricing_integration() -> None:
    src = _source()
    obs = prepare_observations_for_ingestion(src, _raw_obs())
    curve = construct_yield_curve(
        curve_name="UST-PAR",
        curve_version=1,
        currency="USD",
        market="US",
        curve_type=CurveType.TREASURY_REFERENCE,
        yield_semantics=YieldSemantics.PAR_YIELD,
        valuation_date=date(2024, 4, 15),
        source=src,
        observations=obs,
        construction_method=CurveConstructionMethod.DIRECT_PAR_NODES,
        compounding_convention=CompoundingConvention.SEMIANNUAL,
        day_count_convention=DayCountConvention.ACT_ACT_ICMA,
    )
    assert bps_to_decimal(Decimal("125")) == Decimal("0.0125")

    spread = create_credit_spread_observation(
        issuer_or_bond_id="CORP-A",
        reference_curve=curve,
        observation_date=date(2024, 4, 15),
        spread_bps=Decimal("100"),
        spread_type=SpreadType.G_SPREAD,
        currency="USD",
        source_id=src.source_id,
        data_timestamp=src.data_timestamp,
    )

    bond = BondInstrument(
        bond_id=uuid4(),
        name="Corp Bond 1.5Y",
        currency="USD",
        face_value=Decimal("1000.00"),
        coupon_rate=Decimal("0.05"),
        coupon_frequency=CouponFrequency.SEMIANNUAL,
        issue_date=date(2024, 4, 15),
        maturity_date=date(2025, 10, 15),
        day_count_convention=DayCountConvention.ACT_ACT_ICMA,
    )

    ref_res = resolve_market_reference_yield(
        bond, date(2024, 4, 15), [curve], market="US", spread=spread
    )
    assert ref_res.spread_decimal == Decimal("0.0100")
    assert ref_res.all_in_yield_decimal == ref_res.reference_yield_decimal + Decimal("0.0100")

    # Explicit feed into Milestone 3 pricing engine
    priced = price_bond(bond, date(2024, 4, 15), ref_res.all_in_yield_decimal)
    assert priced.dirty_price < Decimal("1000.00")

    # Currency mismatch fails mapping
    eur_bond = BondInstrument(
        bond_id=uuid4(),
        name="EUR Bond",
        currency="EUR",
        face_value=Decimal("1000.00"),
        coupon_rate=Decimal("0.04"),
        coupon_frequency=CouponFrequency.ANNUAL,
        issue_date=date(2024, 4, 15),
        maturity_date=date(2025, 10, 15),
        day_count_convention=DayCountConvention.ACT_ACT_ICMA,
    )
    with pytest.raises(CurveMappingError, match="currency"):
        resolve_market_reference_yield(eur_bond, date(2024, 4, 15), [curve])
