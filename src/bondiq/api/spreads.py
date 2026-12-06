"""Credit spread observation API endpoints."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from bondiq.dependencies import get_db
from bondiq.domain import BondDomainError
from bondiq.market_data import create_credit_spread_observation
from bondiq.repositories import MarketDataRepository
from bondiq.schemas.market_data import CreateCreditSpreadRequest, CreditSpreadResponse

router = APIRouter(prefix="/api/v1/credit-spreads", tags=["credit-spreads"])


@router.post("", response_model=CreditSpreadResponse, status_code=status.HTTP_201_CREATED)
def create_credit_spread(
    payload: CreateCreditSpreadRequest,
    db: Annotated[Session, Depends(get_db)],
) -> CreditSpreadResponse:
    """Validate and persist a credit spread observation."""
    repo = MarketDataRepository(db)
    curve = repo.get_curve(payload.reference_curve_id)
    if curve is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Reference yield curve not found"
        )
    source = repo.get_source(payload.source_id)
    if source is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Market data source not found"
        )

    try:
        spread = create_credit_spread_observation(
            issuer_or_bond_id=payload.issuer_or_bond_id,
            reference_curve=curve,
            observation_date=payload.observation_date,
            spread_bps=payload.spread_bps,
            spread_type=payload.spread_type,
            currency=payload.currency,
            source_id=source.source_id,
            data_timestamp=payload.data_timestamp,
            quality_status=payload.quality_status,
        )
        saved = repo.create_credit_spread(spread)
    except BondDomainError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc

    return CreditSpreadResponse.from_domain(saved)


@router.get("", response_model=list[CreditSpreadResponse], status_code=status.HTTP_200_OK)
def list_credit_spreads(
    db: Annotated[Session, Depends(get_db)],
    issuer_or_bond_id: Annotated[str | None, Query()] = None,
    reference_curve_id: Annotated[UUID | None, Query()] = None,
) -> list[CreditSpreadResponse]:
    """List persisted credit spread observations."""
    spreads = MarketDataRepository(db).list_credit_spreads(
        issuer_or_bond_id=issuer_or_bond_id,
        reference_curve_id=reference_curve_id,
    )
    return [CreditSpreadResponse.from_domain(s) for s in spreads]
