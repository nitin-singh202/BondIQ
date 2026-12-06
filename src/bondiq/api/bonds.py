"""Bond instrument, schedule, and cash-flow API endpoints."""

import logging
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from bondiq.cashflows import generate_cash_flows
from bondiq.dependencies import get_db
from bondiq.domain import BondDomainError, BondInstrument
from bondiq.repositories import BondRepository, DuplicateBondError
from bondiq.schedule import generate_coupon_schedule
from bondiq.schemas import (
    BondCreateRequest,
    BondResponse,
    CashFlowsResponse,
    CouponScheduleResponse,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/bonds", tags=["bonds"])


def _to_bond_response(bond: BondInstrument) -> BondResponse:
    return BondResponse(
        bond_id=UUID(str(bond.bond_id)),
        isin=bond.isin,
        name=bond.name,
        currency=bond.currency,
        face_value=bond.face_value,
        coupon_rate=bond.coupon_rate,
        coupon_frequency=bond.coupon_frequency,
        issue_date=bond.issue_date,
        maturity_date=bond.maturity_date,
        day_count_convention=bond.day_count_convention,
        business_day_convention=bond.business_day_convention,
        end_of_month_rule=bond.end_of_month_rule,
        schedule_generation_rule=bond.schedule_generation_rule,
        stub_policy=bond.stub_policy,
        first_coupon_date=bond.first_coupon_date,
        last_coupon_date=bond.last_coupon_date,
    )


def _get_bond_or_404(bond_id: UUID, db: Session) -> BondInstrument:
    repo = BondRepository(db)
    try:
        bond = repo.get_by_id(bond_id)
    except SQLAlchemyError as exc:
        logger.error("Database error retrieving bond: %s", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve bond instrument",
        ) from exc
    if bond is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Bond instrument not found",
        )
    return bond


@router.post("", response_model=BondResponse, status_code=status.HTTP_201_CREATED)
def create_bond(
    payload: BondCreateRequest,
    db: Annotated[Session, Depends(get_db)],
) -> BondResponse:
    """Validate, persist, and return a new bond instrument."""
    try:
        bond = BondInstrument(
            bond_id=uuid4(),
            isin=payload.isin,
            name=payload.name,
            currency=payload.currency,
            face_value=payload.face_value,
            coupon_rate=payload.coupon_rate,
            coupon_frequency=payload.coupon_frequency,
            issue_date=payload.issue_date,
            maturity_date=payload.maturity_date,
            day_count_convention=payload.day_count_convention,
            business_day_convention=payload.business_day_convention,
            end_of_month_rule=payload.end_of_month_rule,
            schedule_generation_rule=payload.schedule_generation_rule,
            stub_policy=payload.stub_policy,
            first_coupon_date=payload.first_coupon_date,
            last_coupon_date=payload.last_coupon_date,
        )
        # Verify deterministic schedule generation is valid before persisting
        generate_coupon_schedule(bond)
        saved = BondRepository(db).create(bond)
    except DuplicateBondError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    except BondDomainError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc
    except SQLAlchemyError as exc:
        logger.error("Database error creating bond: %s", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to persist bond instrument",
        ) from exc

    return _to_bond_response(saved)


@router.get("/{bond_id}", response_model=BondResponse, status_code=status.HTTP_200_OK)
def get_bond(
    bond_id: UUID,
    db: Annotated[Session, Depends(get_db)],
) -> BondResponse:
    """Retrieve a persisted bond instrument by ID."""
    bond = _get_bond_or_404(bond_id, db)
    return _to_bond_response(bond)


@router.get(
    "/{bond_id}/schedule",
    response_model=CouponScheduleResponse,
    status_code=status.HTTP_200_OK,
)
def get_bond_schedule(
    bond_id: UUID,
    db: Annotated[Session, Depends(get_db)],
) -> CouponScheduleResponse:
    """Generate and return the contractual coupon schedule for a bond."""
    bond = _get_bond_or_404(bond_id, db)
    try:
        schedule = generate_coupon_schedule(bond)
    except BondDomainError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc
    return CouponScheduleResponse.from_domain(schedule)


@router.get(
    "/{bond_id}/cashflows",
    response_model=CashFlowsResponse,
    status_code=status.HTTP_200_OK,
)
def get_bond_cashflows(
    bond_id: UUID,
    db: Annotated[Session, Depends(get_db)],
) -> CashFlowsResponse:
    """Generate and return deterministic coupon and principal cash flows for a bond."""
    bond = _get_bond_or_404(bond_id, db)
    try:
        schedule = generate_coupon_schedule(bond)
        cash_flows = generate_cash_flows(bond, schedule)
    except BondDomainError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc
    return CashFlowsResponse.from_domain(UUID(str(bond.bond_id)), bond.currency, cash_flows)
