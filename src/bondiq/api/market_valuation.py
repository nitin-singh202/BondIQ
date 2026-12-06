"""Market-aware bond valuation, replay, and comparison API endpoints."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from bondiq.api.bonds import _get_bond_or_404
from bondiq.dependencies import get_db
from bondiq.domain import BondDomainError
from bondiq.market_data.domain import (
    CreditSpreadObservation,
    MarketDataSnapshot,
    ReferenceYieldCurve,
)
from bondiq.market_valuation import (
    MarketValuationRequest,
    compare_market_valuation,
    replay_historical_valuation,
    resolve_valuation_yield,
    value_bond_from_market,
)
from bondiq.repositories import MarketDataRepository
from bondiq.schemas.market_valuation import (
    HistoricalReplayApiRequest,
    MarketAwareValuationResponse,
    MarketComparisonApiRequest,
    MarketPriceComparisonResponse,
    MarketValuationApiRequest,
    ResolvedMarketYieldResponse,
)

router = APIRouter(prefix="/api/v1/market-valuation", tags=["market-valuation"])


def _load_market_inputs(
    repo: MarketDataRepository,
    *,
    currency: str,
    snapshot_id: UUID | None,
    spread_id: UUID | None,
) -> tuple[list[ReferenceYieldCurve], CreditSpreadObservation | None, MarketDataSnapshot | None]:
    snapshot: MarketDataSnapshot | None = None
    if snapshot_id is not None:
        snapshot = repo.get_snapshot(snapshot_id)
        if snapshot is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Market data snapshot not found",
            )
        curves = [
            c for cid in snapshot.curve_ids if (c := repo.get_curve(UUID(str(cid)))) is not None
        ]
    else:
        curves = repo.list_curves(currency=currency)

    spread: CreditSpreadObservation | None = None
    if spread_id is not None:
        spread = repo.get_credit_spread(spread_id)
        if spread is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Credit spread observation not found",
            )

    return curves, spread, snapshot


def _to_domain_request(
    payload: MarketValuationApiRequest | HistoricalReplayApiRequest,
    *,
    allow_stale: bool,
) -> MarketValuationRequest:
    return MarketValuationRequest(
        bond_id=payload.bond_id,
        settlement_date=payload.settlement_date,
        valuation_date=payload.valuation_date,
        snapshot_id=payload.snapshot_id,
        spread_id=payload.spread_id,
        expected_spread_type=payload.expected_spread_type,
        market=payload.market,
        preferred_curve_type=payload.preferred_curve_type,
        interpolation_method=payload.interpolation_method,
        allow_extrapolation=payload.allow_extrapolation,
        allow_stale=allow_stale,
    )


@router.post(
    "/resolve-yield",
    response_model=ResolvedMarketYieldResponse,
    status_code=status.HTTP_200_OK,
)
def resolve_market_yield_endpoint(
    payload: MarketValuationApiRequest,
    db: Annotated[Session, Depends(get_db)],
) -> ResolvedMarketYieldResponse:
    """Resolve the market reference yield and provenance without pricing."""
    bond = _get_bond_or_404(payload.bond_id, db)
    repo = MarketDataRepository(db)
    curves, spread, snapshot = _load_market_inputs(
        repo,
        currency=bond.currency,
        snapshot_id=payload.snapshot_id,
        spread_id=payload.spread_id,
    )
    req = _to_domain_request(payload, allow_stale=payload.allow_stale)
    try:
        resolved = resolve_valuation_yield(bond, req, curves, spread=spread, snapshot=snapshot)
    except BondDomainError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc
    return ResolvedMarketYieldResponse.from_domain(resolved)


@router.post(
    "/value",
    response_model=MarketAwareValuationResponse,
    status_code=status.HTTP_200_OK,
)
def value_bond_endpoint(
    payload: MarketValuationApiRequest,
    db: Annotated[Session, Depends(get_db)],
) -> MarketAwareValuationResponse:
    """Resolve market reference yield and compute deterministic price and risk analytics."""
    bond = _get_bond_or_404(payload.bond_id, db)
    repo = MarketDataRepository(db)
    curves, spread, snapshot = _load_market_inputs(
        repo,
        currency=bond.currency,
        snapshot_id=payload.snapshot_id,
        spread_id=payload.spread_id,
    )
    req = _to_domain_request(payload, allow_stale=payload.allow_stale)
    try:
        result = value_bond_from_market(bond, req, curves, spread=spread, snapshot=snapshot)
    except BondDomainError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc
    return MarketAwareValuationResponse.from_domain(result)


@router.post(
    "/replay",
    response_model=MarketAwareValuationResponse,
    status_code=status.HTTP_200_OK,
)
def replay_valuation_endpoint(
    payload: HistoricalReplayApiRequest,
    db: Annotated[Session, Depends(get_db)],
) -> MarketAwareValuationResponse:
    """Reproduce a historical valuation strictly from an immutable snapshot."""
    bond = _get_bond_or_404(payload.bond_id, db)
    repo = MarketDataRepository(db)
    curves, spread, snapshot = _load_market_inputs(
        repo,
        currency=bond.currency,
        snapshot_id=payload.snapshot_id,
        spread_id=payload.spread_id,
    )
    assert snapshot is not None
    req = _to_domain_request(payload, allow_stale=False)
    try:
        result = replay_historical_valuation(bond, req, snapshot, curves, spread=spread)
    except BondDomainError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc
    return MarketAwareValuationResponse.from_domain(result)


@router.post(
    "/compare",
    response_model=MarketPriceComparisonResponse,
    status_code=status.HTTP_200_OK,
)
def compare_valuation_endpoint(
    payload: MarketComparisonApiRequest,
    db: Annotated[Session, Depends(get_db)],
) -> MarketPriceComparisonResponse:
    """Compare theoretical market-aware valuation against an optional observed price."""
    bond = _get_bond_or_404(payload.bond_id, db)
    repo = MarketDataRepository(db)
    curves, spread, snapshot = _load_market_inputs(
        repo,
        currency=bond.currency,
        snapshot_id=payload.snapshot_id,
        spread_id=payload.spread_id,
    )
    req = _to_domain_request(payload, allow_stale=payload.allow_stale)
    try:
        valuation = value_bond_from_market(bond, req, curves, spread=spread, snapshot=snapshot)
        comparison = compare_market_valuation(
            valuation,
            observed_price=payload.observed_price,
            observed_currency=payload.observed_currency,
            price_basis=payload.price_basis,
        )
    except BondDomainError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc
    return MarketPriceComparisonResponse.from_domain(comparison)
