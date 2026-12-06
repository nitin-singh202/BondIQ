"""Market data ingestion, sources, observations, and snapshot API endpoints."""

from datetime import date
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from bondiq.dependencies import get_db
from bondiq.domain import BondDomainError
from bondiq.market_data import (
    DataQualityStatus,
    DuplicateObservationError,
    MarketDataSource,
    prepare_observations_for_ingestion,
)
from bondiq.repositories import MarketDataRepository
from bondiq.schemas.market_data import (
    CreateSnapshotRequest,
    IngestObservationsRequest,
    MarketDataObservationResponse,
    MarketDataSnapshotResponse,
    MarketDataSourceResponse,
)

router = APIRouter(prefix="/api/v1/market-data", tags=["market-data"])


@router.post(
    "/observations",
    response_model=list[MarketDataObservationResponse],
    status_code=status.HTTP_201_CREATED,
)
def ingest_observations(
    payload: IngestObservationsRequest,
    db: Annotated[Session, Depends(get_db)],
) -> list[MarketDataObservationResponse]:
    """Validate, normalize, and persist market data observations with source provenance."""
    repo = MarketDataRepository(db)
    try:
        source_domain = MarketDataSource(
            source_id=uuid4(),
            source_name=payload.source.source_name,
            source_type=payload.source.source_type,
            provider=payload.source.provider,
            source_url=payload.source.source_url,
            retrieved_at=payload.source.retrieved_at,
            data_timestamp=payload.source.data_timestamp,
            currency=payload.source.currency,
            market=payload.source.market,
            dataset_version=payload.source.dataset_version,
            description=payload.source.description,
        )
        saved_source = repo.get_or_create_source(source_domain)
        raw_items = [item.model_dump() for item in payload.observations]
        prepared = prepare_observations_for_ingestion(
            saved_source,
            raw_items,
            reference_date=payload.reference_date,
            max_stale_days=payload.max_stale_days,
            reject_duplicates=not payload.skip_duplicates,
        )
        saved_obs = repo.create_observations(prepared, skip_duplicates=payload.skip_duplicates)
    except DuplicateObservationError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except BondDomainError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc

    return [MarketDataObservationResponse.from_domain(o) for o in saved_obs]


@router.get(
    "/observations",
    response_model=list[MarketDataObservationResponse],
    status_code=status.HTTP_200_OK,
)
def list_observations(
    db: Annotated[Session, Depends(get_db)],
    currency: Annotated[str | None, Query(min_length=3, max_length=3)] = None,
    observation_date: Annotated[date | None, Query()] = None,
    quality_status: Annotated[DataQualityStatus | None, Query()] = None,
) -> list[MarketDataObservationResponse]:
    """Query persisted market data observations."""
    obs = MarketDataRepository(db).list_observations(
        currency=currency,
        observation_date=observation_date,
        quality_status=quality_status,
    )
    return [MarketDataObservationResponse.from_domain(o) for o in obs]


@router.get(
    "/sources",
    response_model=list[MarketDataSourceResponse],
    status_code=status.HTTP_200_OK,
)
def list_sources(
    db: Annotated[Session, Depends(get_db)],
) -> list[MarketDataSourceResponse]:
    """List persisted market data sources."""
    sources = MarketDataRepository(db).list_sources()
    return [MarketDataSourceResponse.from_domain(s) for s in sources]


@router.post(
    "/snapshots",
    response_model=MarketDataSnapshotResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_snapshot(
    payload: CreateSnapshotRequest,
    db: Annotated[Session, Depends(get_db)],
) -> MarketDataSnapshotResponse:
    """Create an immutable historical market data snapshot."""
    try:
        snap = MarketDataRepository(db).create_snapshot(
            snapshot_id=uuid4(),
            valuation_date=payload.valuation_date,
            curve_ids=payload.curve_ids,
            observation_ids=payload.observation_ids,
        )
    except BondDomainError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc
    return MarketDataSnapshotResponse.from_domain(snap)


@router.get(
    "/snapshots/{snapshot_id}",
    response_model=MarketDataSnapshotResponse,
    status_code=status.HTTP_200_OK,
)
def get_snapshot(
    snapshot_id: UUID,
    db: Annotated[Session, Depends(get_db)],
) -> MarketDataSnapshotResponse:
    """Retrieve an immutable market data snapshot by ID."""
    snap = MarketDataRepository(db).get_snapshot(snapshot_id)
    if snap is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Market data snapshot not found"
        )
    return MarketDataSnapshotResponse.from_domain(snap)
