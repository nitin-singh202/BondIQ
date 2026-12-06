"""Reference yield curve construction and interpolation API endpoints."""

from datetime import date
from decimal import Decimal
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from bondiq.dependencies import get_db
from bondiq.domain import BondDomainError
from bondiq.market_data import (
    InterpolationMethod,
    construct_yield_curve,
    interpolate_yield,
)
from bondiq.repositories import MarketDataRepository
from bondiq.schemas.market_data import (
    CreateYieldCurveRequest,
    CurveInterpolateResponse,
    YieldCurveNodeResponse,
    YieldCurveResponse,
)

router = APIRouter(prefix="/api/v1/curves", tags=["curves"])


@router.post("", response_model=YieldCurveResponse, status_code=status.HTTP_201_CREATED)
def create_yield_curve(
    payload: CreateYieldCurveRequest,
    db: Annotated[Session, Depends(get_db)],
) -> YieldCurveResponse:
    """Construct and persist an immutable reference yield curve from validated observations."""
    repo = MarketDataRepository(db)
    source = repo.get_source(payload.source_id)
    if source is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Market data source not found"
        )

    observations = repo.get_observations_by_ids(payload.observation_ids)
    if len(observations) != len(set(payload.observation_ids)):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="One or more observation_ids not found",
        )

    try:
        curve = construct_yield_curve(
            curve_name=payload.curve_name,
            curve_version=payload.curve_version,
            currency=payload.currency,
            market=payload.market,
            curve_type=payload.curve_type,
            yield_semantics=payload.yield_semantics,
            valuation_date=payload.valuation_date,
            source=source,
            observations=observations,
            construction_method=payload.construction_method,
            compounding_convention=payload.compounding_convention,
            day_count_convention=payload.day_count_convention,
        )
        saved = repo.save_curve(curve)
    except BondDomainError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc

    return YieldCurveResponse.from_domain(saved)


@router.get("", response_model=list[YieldCurveResponse], status_code=status.HTTP_200_OK)
def list_curves(
    db: Annotated[Session, Depends(get_db)],
    currency: Annotated[str | None, Query(min_length=3, max_length=3)] = None,
    valuation_date: Annotated[date | None, Query()] = None,
) -> list[YieldCurveResponse]:
    """List persisted reference yield curves."""
    curves = MarketDataRepository(db).list_curves(
        currency=currency, valuation_date=valuation_date
    )
    return [YieldCurveResponse.from_domain(c) for c in curves]


@router.get("/{curve_id}", response_model=YieldCurveResponse, status_code=status.HTTP_200_OK)
def get_curve(
    curve_id: UUID,
    db: Annotated[Session, Depends(get_db)],
) -> YieldCurveResponse:
    """Retrieve a reference yield curve by ID."""
    curve = MarketDataRepository(db).get_curve(curve_id)
    if curve is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Yield curve not found")
    return YieldCurveResponse.from_domain(curve)


@router.get(
    "/{curve_id}/nodes",
    response_model=list[YieldCurveNodeResponse],
    status_code=status.HTTP_200_OK,
)
def get_curve_nodes(
    curve_id: UUID,
    db: Annotated[Session, Depends(get_db)],
) -> list[YieldCurveNodeResponse]:
    """Return sorted nodes of a reference yield curve."""
    curve = MarketDataRepository(db).get_curve(curve_id)
    if curve is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Yield curve not found")
    return [
        YieldCurveNodeResponse(
            tenor_years=n.tenor_years,
            maturity_date=n.maturity_date,
            yield_decimal=n.yield_decimal,
            observation_id=UUID(str(n.observation_id)),
            source_id=UUID(str(n.source_id)),
        )
        for n in curve.nodes
    ]


@router.get(
    "/{curve_id}/yield",
    response_model=CurveInterpolateResponse,
    status_code=status.HTTP_200_OK,
)
@router.get(
    "/{curve_id}/interpolate",
    response_model=CurveInterpolateResponse,
    status_code=status.HTTP_200_OK,
)
def interpolate_curve_yield(
    curve_id: UUID,
    db: Annotated[Session, Depends(get_db)],
    tenor_years: Annotated[Decimal, Query(gt=0)],
    method: Annotated[InterpolationMethod, Query()] = InterpolationMethod.LINEAR,
    allow_extrapolation: Annotated[bool, Query()] = False,
) -> CurveInterpolateResponse:
    """Interpolate a yield at tenor_years on a persisted reference yield curve."""
    curve = MarketDataRepository(db).get_curve(curve_id)
    if curve is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Yield curve not found")

    try:
        y = interpolate_yield(
            curve,
            tenor_years,
            method=method,
            allow_extrapolation=allow_extrapolation,
        )
    except BondDomainError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc

    return CurveInterpolateResponse(
        curve_id=UUID(str(curve.curve_id)),
        curve_version=curve.curve_version,
        yield_semantics=curve.yield_semantics,
        target_tenor_years=tenor_years,
        yield_decimal=y,
        interpolation_method=method,
        allow_extrapolation=allow_extrapolation,
        currency=curve.currency,
    )
