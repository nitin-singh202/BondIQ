"""Unit tests for MarketValuationRequest and resolve_valuation_yield."""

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
    InterpolationError,
    MarketDataObservation,
    MarketDataSource,
    SourceType,
    SpreadType,
    ValueUnit,
    YieldSemantics,
    construct_yield_curve,
    create_credit_spread_observation,
)
from bondiq.market_valuation import (
    IncompatibleMarketConventionError,
    MarketValuationRequest,
    ReferenceYieldResolutionError,
    resolve_valuation_yield,
)


def _setup_curve_and_bond(
    *,
    compounding: CompoundingConvention = CompoundingConvention.SEMIANNUAL,
    semantics: YieldSemantics = YieldSemantics.PAR_YIELD,
    method: CurveConstructionMethod = CurveConstructionMethod.DIRECT_PAR_NODES,
):
    ts = datetime(2024, 4, 15, 16, 0, tzinfo=UTC)
    src = MarketDataSource(
        source_id=uuid4(),
        source_name="mv-unit-src",
        source_type=SourceType.SYNTHETIC_DATASET,
        provider="Unit",
        retrieved_at=ts,
        data_timestamp=ts,
        currency="USD",
        market="US",
        dataset_version="v1",
        description="Unit",
    )
    obs1 = MarketDataObservation(
        observation_id=uuid4(),
        instrument_id="N1",
        instrument_type="NOTE",
        observation_date=date(2024, 4, 15),
        tenor_years=Decimal("1"),
        maturity_date=date(2025, 4, 15),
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
    obs2 = MarketDataObservation(
        observation_id=uuid4(),
        instrument_id="N5",
        instrument_type="NOTE",
        observation_date=date(2024, 4, 15),
        tenor_years=Decimal("5"),
        maturity_date=date(2029, 4, 15),
        observed_value=Decimal("0.046"),
        normalized_decimal_value=Decimal("0.046"),
        currency="USD",
        unit=ValueUnit.DECIMAL_YIELD,
        source_id=src.source_id,
        data_timestamp=ts,
        ingestion_timestamp=ts,
        quality_status=DataQualityStatus.VALID,
        dataset_version="v1",
    )
    curve = construct_yield_curve(
        curve_name="UST-UNIT",
        curve_version=1,
        currency="USD",
        market="US",
        curve_type=CurveType.TREASURY_REFERENCE,
        yield_semantics=semantics,
        valuation_date=date(2024, 4, 15),
        source=src,
        observations=[obs1, obs2],
        construction_method=method,
        compounding_convention=compounding,
        day_count_convention=DayCountConvention.ACT_ACT_ICMA,
    )
    bond = BondInstrument(
        bond_id=uuid4(),
        name="Unit Corp 3Y",
        currency="USD",
        face_value=Decimal("1000.00"),
        coupon_rate=Decimal("0.05"),
        coupon_frequency=CouponFrequency.SEMIANNUAL,
        issue_date=date(2024, 4, 15),
        maturity_date=date(2027, 4, 15),
        day_count_convention=DayCountConvention.ACT_ACT_ICMA,
    )
    return src, curve, bond


def test_resolve_valuation_yield_with_spread_and_provenance() -> None:
    src, curve, bond = _setup_curve_and_bond()
    spread = create_credit_spread_observation(
        issuer_or_bond_id="UNIT-CORP",
        reference_curve=curve,
        observation_date=date(2024, 4, 15),
        spread_bps=Decimal("125"),
        spread_type=SpreadType.G_SPREAD,
        currency="USD",
        source_id=src.source_id,
        data_timestamp=src.data_timestamp,
    )
    req = MarketValuationRequest(
        bond_id=bond.bond_id,  # type: ignore[arg-type]
        settlement_date=date(2024, 4, 15),
        valuation_date=date(2024, 4, 15),
        spread_id=spread.spread_id,  # type: ignore[arg-type]
        expected_spread_type=SpreadType.G_SPREAD,
        market="US",
    )
    res = resolve_valuation_yield(bond, req, [curve], spread=spread)
    assert res.reference_curve_id == curve.curve_id
    assert res.spread_bps == Decimal("125")
    assert res.spread_decimal == Decimal("0.0125")
    assert res.resolved_market_yield == res.interpolated_reference_yield + Decimal("0.0125")
    assert res.provenance.spread_type == SpreadType.G_SPREAD
    assert len(res.warnings) == 2


def test_resolver_rejects_continuous_curve_missing_spread_and_mismatch() -> None:
    src, cont_curve, bond = _setup_curve_and_bond(
        compounding=CompoundingConvention.CONTINUOUS,
        semantics=YieldSemantics.ZERO_RATE,
        method=CurveConstructionMethod.DIRECT_ZERO_NODES,
    )
    req = MarketValuationRequest(
        bond_id=bond.bond_id,  # type: ignore[arg-type]
        settlement_date=date(2024, 4, 15),
        valuation_date=date(2024, 4, 15),
    )
    with pytest.raises(IncompatibleMarketConventionError, match="Continuous compounding"):
        resolve_valuation_yield(bond, req, [cont_curve])

    _, curve, _ = _setup_curve_and_bond()
    req_missing_spread = MarketValuationRequest(
        bond_id=bond.bond_id,  # type: ignore[arg-type]
        settlement_date=date(2024, 4, 15),
        valuation_date=date(2024, 4, 15),
        spread_id=uuid4(),
    )
    with pytest.raises(ReferenceYieldResolutionError, match="was not found"):
        resolve_valuation_yield(bond, req_missing_spread, [curve], spread=None)

    spread = create_credit_spread_observation(
        issuer_or_bond_id="UNIT-CORP",
        reference_curve=curve,
        observation_date=date(2024, 4, 15),
        spread_bps=Decimal("50"),
        spread_type=SpreadType.I_SPREAD,
        currency="USD",
        source_id=src.source_id,
        data_timestamp=src.data_timestamp,
    )
    req_bad_type = MarketValuationRequest(
        bond_id=bond.bond_id,  # type: ignore[arg-type]
        settlement_date=date(2024, 4, 15),
        valuation_date=date(2024, 4, 15),
        spread_id=spread.spread_id,  # type: ignore[arg-type]
        expected_spread_type=SpreadType.Z_SPREAD,
    )
    with pytest.raises(IncompatibleMarketConventionError, match="does not match expected"):
        resolve_valuation_yield(bond, req_bad_type, [curve], spread=spread)

    # Out-of-range maturity without extrapolation
    long_bond = BondInstrument(
        bond_id=uuid4(),
        name="10Y Bond",
        currency="USD",
        face_value=Decimal("1000"),
        coupon_rate=Decimal("0.05"),
        coupon_frequency=CouponFrequency.SEMIANNUAL,
        issue_date=date(2024, 4, 15),
        maturity_date=date(2034, 4, 15),
        day_count_convention=DayCountConvention.ACT_ACT_ICMA,
    )
    with pytest.raises(InterpolationError, match="extrapolation is disabled"):
        resolve_valuation_yield(long_bond, req, [curve])

    # Missing curve for EUR
    eur_bond = BondInstrument(
        bond_id=uuid4(),
        name="EUR Bond",
        currency="EUR",
        face_value=Decimal("1000"),
        coupon_rate=Decimal("0.04"),
        coupon_frequency=CouponFrequency.ANNUAL,
        issue_date=date(2024, 4, 15),
        maturity_date=date(2027, 4, 15),
        day_count_convention=DayCountConvention.ACT_ACT_ICMA,
    )
    with pytest.raises(CurveMappingError, match="currency"):
        resolve_valuation_yield(eur_bond, req, [curve])
