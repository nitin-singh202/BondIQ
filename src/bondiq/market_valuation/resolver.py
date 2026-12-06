"""Reference yield resolver connecting bond instruments to M4 market data."""

from collections.abc import Sequence

from bondiq.domain import BondInstrument
from bondiq.market_data.domain import (
    CreditSpreadObservation,
    MarketDataSnapshot,
    ReferenceYieldCurve,
)
from bondiq.market_data.enums import (
    CompoundingConvention,
    DataQualityStatus,
    SpreadType,
    YieldSemantics,
)
from bondiq.market_data.mapping import resolve_market_reference_yield
from bondiq.market_valuation.domain import (
    MarketValuationRequest,
    ResolvedMarketYield,
    ValuationClassification,
    ValuationProvenance,
)
from bondiq.market_valuation.exceptions import (
    HistoricalReplayError,
    IncompatibleMarketConventionError,
    ReferenceYieldResolutionError,
)
from bondiq.pricing.accrued_interest import validate_settlement_date


def resolve_valuation_yield(
    bond: BondInstrument,
    request: MarketValuationRequest,
    curves: Sequence[ReferenceYieldCurve],
    *,
    spread: CreditSpreadObservation | None = None,
    snapshot: MarketDataSnapshot | None = None,
) -> ResolvedMarketYield:
    """Resolve an unrounded market reference yield (+ optional spread) for a bond."""
    validate_settlement_date(bond, request.settlement_date)

    if request.spread_id is not None and spread is None:
        raise ReferenceYieldResolutionError(
            f"Requested spread_id ({request.spread_id}) was not found"
        )
    if (
        request.expected_spread_type is not None
        and spread is not None
        and spread.spread_type != request.expected_spread_type
    ):
        raise IncompatibleMarketConventionError(
            f"Spread type '{spread.spread_type.value}' does not match expected "
            f"'{request.expected_spread_type.value}'"
        )

    candidate_curves = list(curves)
    if request.snapshot_id is not None:
        if snapshot is None:
            raise HistoricalReplayError(f"Snapshot {request.snapshot_id} not found")
        if snapshot.valuation_date != request.valuation_date and not request.allow_stale:
            raise HistoricalReplayError(
                f"Snapshot valuation_date ({snapshot.valuation_date}) does not match "
                f"requested valuation_date ({request.valuation_date})"
            )
        allowed_curve_ids = set(snapshot.curve_ids)
        candidate_curves = [c for c in curves if c.curve_id in allowed_curve_ids]
        if not candidate_curves:
            raise HistoricalReplayError(
                f"Snapshot {request.snapshot_id} contains no eligible reference curves"
            )

    ref_res = resolve_market_reference_yield(
        bond,
        request.valuation_date,
        candidate_curves,
        market=request.market,
        preferred_curve_type=request.preferred_curve_type,
        interpolation_method=request.interpolation_method,
        allow_extrapolation=request.allow_extrapolation,
        allow_stale=request.allow_stale,
        spread=spread,
        snapshot_id=request.snapshot_id,
    )

    selected_curve = next(c for c in candidate_curves if c.curve_id == ref_res.curve_id)

    if selected_curve.compounding_convention == CompoundingConvention.CONTINUOUS:
        raise IncompatibleMarketConventionError(
            "Continuous compounding curves cannot be silently passed as nominal YTM to M3"
        )
    if selected_curve.compounding_convention.value != bond.coupon_frequency.value:
        raise IncompatibleMarketConventionError(
            f"Curve compounding '{selected_curve.compounding_convention.value}' does not match "
            f"bond coupon frequency '{bond.coupon_frequency.value}'"
        )

    obs_ids = tuple(n.observation_id for n in selected_curve.nodes)
    if snapshot is not None and snapshot.observation_ids:
        allowed_obs = set(snapshot.observation_ids)
        if not set(obs_ids).issubset(allowed_obs):
            raise HistoricalReplayError(
                f"Snapshot {request.snapshot_id} is missing one or more curve observation_ids"
            )

    if spread is not None:
        if snapshot is not None and snapshot.source_ids:
            if spread.source_id not in set(snapshot.source_ids):
                raise HistoricalReplayError(
                    f"Spread {spread.spread_id} source_id ({spread.source_id}) is not part of "
                    f"snapshot {request.snapshot_id}"
                )
        if spread.observation_date > request.valuation_date:
            raise ReferenceYieldResolutionError(
                f"Spread observation_date ({spread.observation_date}) cannot follow "
                f"valuation_date ({request.valuation_date})"
            )
        if spread.observation_date != request.valuation_date and not request.allow_stale:
            raise ReferenceYieldResolutionError(
                f"Spread observation_date ({spread.observation_date}) does not match "
                f"valuation_date ({request.valuation_date}) and allow_stale=False"
            )
        if (
            spread.spread_type == SpreadType.Z_SPREAD
            and selected_curve.yield_semantics == YieldSemantics.PAR_YIELD
        ):
            raise IncompatibleMarketConventionError(
                "Z_SPREAD cannot be applied to a PAR_YIELD curve"
            )

    warnings: list[str] = []
    if selected_curve.yield_semantics == YieldSemantics.PAR_YIELD:
        classification = ValuationClassification.INDICATIVE_PAR_YIELD_PROXY
        warnings.append(
            "Indicative proxy valuation: reference curve is a PAR_YIELD curve; "
            "par-to-zero bootstrapping is not implemented and par yield is not a calibrated YTM."
        )
    elif spread is not None:
        classification = ValuationClassification.INDICATIVE_ADDITIVE_SPREAD_PROXY
    else:
        classification = ValuationClassification.DIRECT_NOMINAL_REFERENCE_YIELD

    if spread is not None:
        warnings.append(
            f"Applied simplified additive {spread.spread_type.value} convention "
            "(not calibrated Z-spread valuation)."
        )
    provenance = ValuationProvenance(
        curve_id=selected_curve.curve_id,
        curve_name=selected_curve.curve_name,
        curve_version=selected_curve.curve_version,
        curve_valuation_date=selected_curve.valuation_date,
        yield_semantics=selected_curve.yield_semantics,
        compounding_convention=selected_curve.compounding_convention,
        interpolation_method=request.interpolation_method,
        source_id=selected_curve.source_id,
        observation_ids=obs_ids,
        snapshot_id=request.snapshot_id,
        spread_id=spread.spread_id if spread else None,
        spread_type=spread.spread_type if spread else None,
        selection_reason=ref_res.mapping_reason,
    )

    return ResolvedMarketYield(
        bond_id=bond.bond_id,
        reference_curve_id=selected_curve.curve_id,
        curve_version=selected_curve.curve_version,
        curve_valuation_date=selected_curve.valuation_date,
        interpolated_reference_yield=ref_res.reference_yield_decimal,
        reference_yield_semantics=selected_curve.yield_semantics,
        interpolation_method=request.interpolation_method,
        target_tenor_years=ref_res.maturity_tenor_years,
        spread_type=ref_res.spread_type,
        spread_bps=ref_res.spread_bps,
        spread_decimal=ref_res.spread_decimal,
        resolved_market_yield=ref_res.all_in_yield_decimal,
        source_observation_ids=obs_ids,
        snapshot_id=request.snapshot_id,
        data_quality_status=DataQualityStatus.VALID,
        currency=bond.currency,
        provenance=provenance,
        valuation_classification=classification,
        warnings=tuple(warnings),
    )
