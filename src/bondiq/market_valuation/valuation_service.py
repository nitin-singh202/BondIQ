"""Market-aware bond valuation and historical snapshot replay services."""

from collections.abc import Sequence

from bondiq.domain import BondInstrument
from bondiq.market_data.domain import (
    CreditSpreadObservation,
    MarketDataSnapshot,
    ReferenceYieldCurve,
)
from bondiq.market_valuation.domain import (
    MarketAwareValuationResult,
    MarketValuationRequest,
)
from bondiq.market_valuation.exceptions import HistoricalReplayError
from bondiq.market_valuation.resolver import resolve_valuation_yield
from bondiq.pricing import calculate_bond_analytics


def value_bond_from_market(
    bond: BondInstrument,
    request: MarketValuationRequest,
    curves: Sequence[ReferenceYieldCurve],
    *,
    spread: CreditSpreadObservation | None = None,
    snapshot: MarketDataSnapshot | None = None,
) -> MarketAwareValuationResult:
    """Resolve market yield + spread and value the bond via the M3 pricing engine."""
    resolved = resolve_valuation_yield(
        bond,
        request,
        curves,
        spread=spread,
        snapshot=snapshot,
    )
    analytics = calculate_bond_analytics(
        bond,
        request.settlement_date,
        resolved.resolved_market_yield,
    )

    return MarketAwareValuationResult(
        bond_id=bond.bond_id,
        valuation_date=request.valuation_date,
        settlement_date=request.settlement_date,
        snapshot_id=request.snapshot_id,
        resolved_market_yield=resolved,
        pricing_yield=resolved.resolved_market_yield,
        clean_price=analytics.price.clean_price,
        dirty_price=analytics.price.dirty_price,
        accrued_interest=analytics.price.accrued_interest,
        currency=bond.currency,
        macaulay_duration=analytics.risk.macaulay_duration,
        modified_duration=analytics.risk.modified_duration,
        convexity=analytics.risk.convexity,
        dv01=analytics.risk.dv01,
        provenance=resolved.provenance,
        valuation_classification=resolved.valuation_classification,
        warnings=resolved.warnings,
    )


def replay_historical_valuation(
    bond: BondInstrument,
    request: MarketValuationRequest,
    snapshot: MarketDataSnapshot,
    snapshot_curves: Sequence[ReferenceYieldCurve],
    *,
    spread: CreditSpreadObservation | None = None,
) -> MarketAwareValuationResult:
    """Reproduce a historical valuation strictly from an immutable MarketDataSnapshot."""
    if request.snapshot_id is None or request.snapshot_id != snapshot.snapshot_id:
        raise HistoricalReplayError(
            "Historical replay requires request.snapshot_id to match the provided snapshot"
        )

    available_ids = {c.curve_id for c in snapshot_curves}
    if not set(snapshot.curve_ids).issubset(available_ids):
        raise HistoricalReplayError(
            f"Snapshot {snapshot.snapshot_id} references curves not present in snapshot_curves"
        )

    return value_bond_from_market(
        bond,
        request,
        snapshot_curves,
        spread=spread,
        snapshot=snapshot,
    )
