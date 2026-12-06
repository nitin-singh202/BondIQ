"""Focused financial audit tests for Milestone 5 valuation, spreads, and snapshots."""

from datetime import UTC, date, datetime
from decimal import Decimal
from uuid import uuid4

import pytest
from tests.unit.test_market_valuation_resolver import _setup_curve_and_bond

from bondiq.domain import BondInstrument, CouponFrequency, DayCountConvention
from bondiq.market_data import (
    CompoundingConvention,
    CurveConstructionMethod,
    CurveType,
    DataQualityStatus,
    MarketDataObservation,
    MarketDataSnapshot,
    MarketDataSource,
    SourceType,
    SpreadType,
    ValueUnit,
    YieldSemantics,
    construct_yield_curve,
    create_credit_spread_observation,
)
from bondiq.market_valuation import (
    HistoricalReplayError,
    IncompatibleMarketConventionError,
    MarketValuationRequest,
    ObservedPriceBasis,
    ReferenceYieldResolutionError,
    ValuationClassification,
    compare_market_valuation,
    replay_historical_valuation,
    resolve_valuation_yield,
    value_bond_from_market,
)
from bondiq.pricing import calculate_bond_analytics


def test_par_yield_and_zero_rate_valuation_classifications() -> None:
    src, par_curve, bond = _setup_curve_and_bond(
        semantics=YieldSemantics.PAR_YIELD,
        method=CurveConstructionMethod.DIRECT_PAR_NODES,
        compounding=CompoundingConvention.SEMIANNUAL,
    )
    req = MarketValuationRequest(
        bond_id=bond.bond_id,  # type: ignore[arg-type]
        settlement_date=date(2024, 4, 15),
        valuation_date=date(2024, 4, 15),
    )
    par_val = value_bond_from_market(bond, req, [par_curve])
    assert par_val.valuation_classification == ValuationClassification.INDICATIVE_PAR_YIELD_PROXY
    assert any("Indicative proxy valuation" in w for w in par_val.warnings)

    _, zero_curve, _ = _setup_curve_and_bond(
        semantics=YieldSemantics.ZERO_RATE,
        method=CurveConstructionMethod.DIRECT_ZERO_NODES,
        compounding=CompoundingConvention.SEMIANNUAL,
    )
    zero_val = value_bond_from_market(bond, req, [zero_curve])
    assert zero_val.valuation_classification == (
        ValuationClassification.DIRECT_NOMINAL_REFERENCE_YIELD
    )

    # Z_SPREAD rejected on PAR_YIELD, allowed on ZERO_RATE
    par_z_spread = create_credit_spread_observation(
        issuer_or_bond_id="CORP",
        reference_curve=par_curve,
        observation_date=date(2024, 4, 15),
        spread_bps=Decimal("50"),
        spread_type=SpreadType.Z_SPREAD,
        currency="USD",
        source_id=src.source_id,
        data_timestamp=src.data_timestamp,
    )
    req_z = MarketValuationRequest(
        bond_id=bond.bond_id,  # type: ignore[arg-type]
        settlement_date=date(2024, 4, 15),
        valuation_date=date(2024, 4, 15),
        spread_id=par_z_spread.spread_id,  # type: ignore[arg-type]
    )
    with pytest.raises(IncompatibleMarketConventionError, match="Z_SPREAD cannot be applied"):
        resolve_valuation_yield(bond, req_z, [par_curve], spread=par_z_spread)

    zero_z_spread = create_credit_spread_observation(
        issuer_or_bond_id="CORP",
        reference_curve=zero_curve,
        observation_date=date(2024, 4, 15),
        spread_bps=Decimal("50"),
        spread_type=SpreadType.Z_SPREAD,
        currency="USD",
        source_id=src.source_id,
        data_timestamp=src.data_timestamp,
    )
    zero_z_val = value_bond_from_market(bond, req_z, [zero_curve], spread=zero_z_spread)
    assert zero_z_val.valuation_classification == (
        ValuationClassification.INDICATIVE_ADDITIVE_SPREAD_PROXY
    )


def test_snapshot_membership_and_spread_date_enforcement() -> None:
    src, curve, bond = _setup_curve_and_bond()

    # Snapshot missing one of the curve's observation_ids -> HistoricalReplayError
    incomplete_snap = MarketDataSnapshot(
        snapshot_id=uuid4(),
        valuation_date=date(2024, 4, 15),
        source_ids=(src.source_id,),
        dataset_versions=("v1",),
        curve_ids=(curve.curve_id,),
        observation_ids=(curve.nodes[0].observation_id,),  # missing 2nd node obs
        quality_summary={"VALID": 1},
        created_at=datetime(2024, 4, 15, 16, 0, tzinfo=UTC),
    )
    req = MarketValuationRequest(
        bond_id=bond.bond_id,  # type: ignore[arg-type]
        settlement_date=date(2024, 4, 15),
        valuation_date=date(2024, 4, 15),
        snapshot_id=incomplete_snap.snapshot_id,  # type: ignore[arg-type]
    )
    with pytest.raises(HistoricalReplayError, match="missing one or more curve observation_ids"):
        replay_historical_valuation(bond, req, incomplete_snap, [curve])

    # Snapshot belonging to a different valuation_date -> HistoricalReplayError
    wrong_date_snap = MarketDataSnapshot(
        snapshot_id=uuid4(),
        valuation_date=date(2024, 4, 14),
        source_ids=(src.source_id,),
        dataset_versions=("v1",),
        curve_ids=(curve.curve_id,),
        observation_ids=tuple(n.observation_id for n in curve.nodes),
        quality_summary={"VALID": 2},
        created_at=datetime(2024, 4, 14, 16, 0, tzinfo=UTC),
    )
    req_wrong_date = MarketValuationRequest(
        bond_id=bond.bond_id,  # type: ignore[arg-type]
        settlement_date=date(2024, 4, 15),
        valuation_date=date(2024, 4, 15),
        snapshot_id=wrong_date_snap.snapshot_id,  # type: ignore[arg-type]
    )
    with pytest.raises(HistoricalReplayError, match="does not match requested valuation_date"):
        replay_historical_valuation(bond, req_wrong_date, wrong_date_snap, [curve])

    # Stale spread observation_date rejected when allow_stale=False
    stale_spread = create_credit_spread_observation(
        issuer_or_bond_id="CORP",
        reference_curve=curve,
        observation_date=date(2024, 4, 10),
        spread_bps=Decimal("50"),
        spread_type=SpreadType.G_SPREAD,
        currency="USD",
        source_id=src.source_id,
        data_timestamp=src.data_timestamp,
    )
    req_stale_spread = MarketValuationRequest(
        bond_id=bond.bond_id,  # type: ignore[arg-type]
        settlement_date=date(2024, 4, 15),
        valuation_date=date(2024, 4, 15),
        spread_id=stale_spread.spread_id,  # type: ignore[arg-type]
    )
    with pytest.raises(ReferenceYieldResolutionError, match="does not match valuation_date"):
        resolve_valuation_yield(bond, req_stale_spread, [curve], spread=stale_spread)


def test_m5_matches_m3_across_coupon_frequencies_zero_coupon_and_negative_yield() -> None:
    ts = datetime(2024, 4, 15, 16, 0, tzinfo=UTC)
    src = MarketDataSource(
        source_id=uuid4(),
        source_name="m3-m5-parity",
        source_type=SourceType.SYNTHETIC_DATASET,
        provider="Audit",
        retrieved_at=ts,
        data_timestamp=ts,
        currency="USD",
        market="US",
        dataset_version="v1",
        description="Audit",
    )
    for y_val in (Decimal("-0.0123456"), Decimal("0.0000000"), Decimal("0.0512345")):
        obs1 = MarketDataObservation(
            observation_id=uuid4(),
            instrument_id="N1",
            instrument_type="ZERO",
            observation_date=date(2024, 4, 15),
            tenor_years=Decimal("1"),
            maturity_date=date(2025, 4, 15),
            observed_value=y_val,
            normalized_decimal_value=y_val,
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
            instrument_type="ZERO",
            observation_date=date(2024, 4, 15),
            tenor_years=Decimal("5"),
            maturity_date=date(2029, 4, 15),
            observed_value=y_val,
            normalized_decimal_value=y_val,
            currency="USD",
            unit=ValueUnit.DECIMAL_YIELD,
            source_id=src.source_id,
            data_timestamp=ts,
            ingestion_timestamp=ts,
            quality_status=DataQualityStatus.VALID,
            dataset_version="v1",
        )
        for freq, comp, coupon in (
            (CouponFrequency.ANNUAL, CompoundingConvention.ANNUAL, Decimal("0.04")),
            (CouponFrequency.SEMIANNUAL, CompoundingConvention.SEMIANNUAL, Decimal("0")),
        ):
            curve = construct_yield_curve(
                curve_name=f"FLAT-{freq.value}",
                curve_version=1,
                currency="USD",
                market="US",
                curve_type=CurveType.TREASURY_REFERENCE,
                yield_semantics=YieldSemantics.ZERO_RATE,
                valuation_date=date(2024, 4, 15),
                source=src,
                observations=[obs1, obs2],
                construction_method=CurveConstructionMethod.DIRECT_ZERO_NODES,
                compounding_convention=comp,
                day_count_convention=DayCountConvention.ACT_ACT_ICMA,
            )
            bond = BondInstrument(
                bond_id=uuid4(),
                name="Parity Bond",
                currency="USD",
                face_value=Decimal("1000"),
                coupon_rate=coupon,
                coupon_frequency=freq,
                issue_date=date(2024, 1, 15),
                maturity_date=date(2027, 1, 15),
                day_count_convention=DayCountConvention.ACT_ACT_ICMA,
            )
            settle = date(2024, 4, 15)  # between coupon dates
            req = MarketValuationRequest(
                bond_id=bond.bond_id,  # type: ignore[arg-type]
                settlement_date=settle,
                valuation_date=date(2024, 4, 15),
            )
            m5 = value_bond_from_market(bond, req, [curve])
            m3 = calculate_bond_analytics(bond, settle, y_val)
            assert m5.pricing_yield == y_val
            assert m5.dirty_price == m3.price.dirty_price
            assert m5.clean_price == m3.price.clean_price
            assert m5.accrued_interest == m3.price.accrued_interest
            assert m5.macaulay_duration == m3.risk.macaulay_duration
            assert m5.dv01 == m3.risk.dv01


def test_clean_vs_dirty_comparison_basis_and_signs() -> None:
    _, curve, _ = _setup_curve_and_bond()
    bond = BondInstrument(
        bond_id=uuid4(),
        name="Mid-Period Bond",
        currency="USD",
        face_value=Decimal("1000"),
        coupon_rate=Decimal("0.05"),
        coupon_frequency=CouponFrequency.SEMIANNUAL,
        issue_date=date(2024, 1, 15),
        maturity_date=date(2027, 1, 15),
        day_count_convention=DayCountConvention.ACT_ACT_ICMA,
    )
    req = MarketValuationRequest(
        bond_id=bond.bond_id,  # type: ignore[arg-type]
        settlement_date=date(2024, 4, 15),
        valuation_date=date(2024, 4, 15),
    )
    val = value_bond_from_market(bond, req, [curve])
    assert val.dirty_price > val.clean_price

    cmp_dirty = compare_market_valuation(
        val,
        observed_price=val.dirty_price,
        observed_currency="USD",
        price_basis=ObservedPriceBasis.DIRTY,
    )
    assert cmp_dirty.theoretical_price_basis == ObservedPriceBasis.DIRTY
    assert cmp_dirty.observed_price_basis == ObservedPriceBasis.DIRTY
    assert cmp_dirty.price_difference == Decimal("0.00")

    cmp_none = compare_market_valuation(val)
    assert cmp_none.observed_price_basis is None


def test_nominal_compounding_mismatch_and_spread_snapshot_membership() -> None:
    src, semi_curve, _ = _setup_curve_and_bond(compounding=CompoundingConvention.SEMIANNUAL)
    q_bond = BondInstrument(
        bond_id=uuid4(),
        name="Quarterly Bond",
        currency="USD",
        face_value=Decimal("1000"),
        coupon_rate=Decimal("0.04"),
        coupon_frequency=CouponFrequency.QUARTERLY,
        issue_date=date(2024, 4, 15),
        maturity_date=date(2027, 4, 15),
        day_count_convention=DayCountConvention.ACT_ACT_ICMA,
    )
    req_q = MarketValuationRequest(
        bond_id=q_bond.bond_id,  # type: ignore[arg-type]
        settlement_date=date(2024, 4, 15),
        valuation_date=date(2024, 4, 15),
    )
    with pytest.raises(IncompatibleMarketConventionError, match="does not match bond coupon"):
        resolve_valuation_yield(q_bond, req_q, [semi_curve])

    # Spread from a source not linked to snapshot -> HistoricalReplayError
    semi_bond = BondInstrument(
        bond_id=uuid4(),
        name="Semiannual Bond",
        currency="USD",
        face_value=Decimal("1000"),
        coupon_rate=Decimal("0.05"),
        coupon_frequency=CouponFrequency.SEMIANNUAL,
        issue_date=date(2024, 4, 15),
        maturity_date=date(2027, 4, 15),
        day_count_convention=DayCountConvention.ACT_ACT_ICMA,
    )
    snap = MarketDataSnapshot(
        snapshot_id=uuid4(),
        valuation_date=date(2024, 4, 15),
        source_ids=(src.source_id,),
        dataset_versions=("v1",),
        curve_ids=(semi_curve.curve_id,),
        observation_ids=tuple(n.observation_id for n in semi_curve.nodes),
        quality_summary={"VALID": 2},
        created_at=datetime(2024, 4, 15, 16, 0, tzinfo=UTC),
    )
    foreign_spread = create_credit_spread_observation(
        issuer_or_bond_id="FOREIGN",
        reference_curve=semi_curve,
        observation_date=date(2024, 4, 15),
        spread_bps=Decimal("50"),
        spread_type=SpreadType.G_SPREAD,
        currency="USD",
        source_id=uuid4(),  # not in snap.source_ids
        data_timestamp=src.data_timestamp,
    )
    req_snap = MarketValuationRequest(
        bond_id=semi_bond.bond_id,  # type: ignore[arg-type]
        settlement_date=date(2024, 4, 15),
        valuation_date=date(2024, 4, 15),
        snapshot_id=snap.snapshot_id,  # type: ignore[arg-type]
        spread_id=foreign_spread.spread_id,  # type: ignore[arg-type]
    )
    with pytest.raises(HistoricalReplayError, match="is not part of snapshot"):
        resolve_valuation_yield(
            semi_bond, req_snap, [semi_curve], spread=foreign_spread, snapshot=snap
        )
