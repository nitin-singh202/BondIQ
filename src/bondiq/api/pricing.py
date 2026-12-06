"""Bond pricing, YTM, risk analytics, and batch pricing API endpoints."""

import time
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from bondiq.analytics import (
    DEFAULT_MAX_BATCH_SIZE,
    BatchPricingItemRequest,
    price_bond_batch,
)
from bondiq.api.bonds import _get_bond_or_404
from bondiq.dependencies import get_db
from bondiq.domain import BondDomainError
from bondiq.pricing import (
    calculate_bond_analytics,
    calculate_risk_metrics,
    price_bond,
    solve_ytm,
)
from bondiq.repositories.bond_repository import BondRepository
from bondiq.schemas.analytics import (
    BatchPricingItemResponse,
    BatchPricingRequest,
    BatchPricingResponse,
)
from bondiq.schemas.pricing import (
    BondAnalyticsResponse,
    BondPriceRequest,
    BondPriceResponse,
    BondRiskRequest,
    BondRiskResponse,
    BondYTMRequest,
    BondYTMResponse,
)

router = APIRouter(prefix="/api/v1/pricing", tags=["pricing"])


@router.post("/price", response_model=BondPriceResponse, status_code=status.HTTP_200_OK)
def compute_bond_price(
    payload: BondPriceRequest,
    db: Annotated[Session, Depends(get_db)],
) -> BondPriceResponse:
    """Calculate clean price, dirty price, and accrued interest for a persisted bond."""
    bond = _get_bond_or_404(payload.bond_id, db)
    try:
        result = price_bond(bond, payload.settlement_date, payload.annual_yield)
    except BondDomainError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc
    return BondPriceResponse.from_domain(result)


@router.post("/ytm", response_model=BondYTMResponse, status_code=status.HTTP_200_OK)
def compute_bond_ytm(
    payload: BondYTMRequest,
    db: Annotated[Session, Depends(get_db)],
) -> BondYTMResponse:
    """Solve for nominal annual YTM from dirty or clean price."""
    bond = _get_bond_or_404(payload.bond_id, db)
    try:
        result = solve_ytm(
            bond,
            payload.settlement_date,
            dirty_price=payload.dirty_price,
            clean_price=payload.clean_price,
        )
    except BondDomainError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc
    return BondYTMResponse.from_domain(result)


@router.post("/risk", response_model=BondRiskResponse, status_code=status.HTTP_200_OK)
def compute_bond_risk(
    payload: BondRiskRequest,
    db: Annotated[Session, Depends(get_db)],
) -> BondRiskResponse:
    """Calculate Macaulay duration, modified duration, convexity, and DV01."""
    bond = _get_bond_or_404(payload.bond_id, db)
    try:
        result = calculate_risk_metrics(bond, payload.settlement_date, payload.annual_yield)
    except BondDomainError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc
    return BondRiskResponse.from_domain(result)


@router.post("/analytics", response_model=BondAnalyticsResponse, status_code=status.HTTP_200_OK)
def compute_bond_analytics(
    payload: BondRiskRequest,
    db: Annotated[Session, Depends(get_db)],
) -> BondAnalyticsResponse:
    """Calculate combined pricing and risk analytics for a persisted bond."""
    bond = _get_bond_or_404(payload.bond_id, db)
    try:
        result = calculate_bond_analytics(bond, payload.settlement_date, payload.annual_yield)
    except BondDomainError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc
    return BondAnalyticsResponse.from_domain(result)


@router.post("/batch", response_model=BatchPricingResponse, status_code=status.HTTP_200_OK)
def compute_batch_pricing(
    payload: BatchPricingRequest,
    db: Annotated[Session, Depends(get_db)],
) -> BatchPricingResponse:
    """Price a batch of persisted bonds deterministically with per-item error isolation."""
    total = len(payload.items)
    if total == 0:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Batch pricing request must contain at least one item",
        )
    if total > DEFAULT_MAX_BATCH_SIZE:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Batch size ({total}) exceeds configured limit ({DEFAULT_MAX_BATCH_SIZE})",
        )

    t0 = time.perf_counter()
    repo = BondRepository(db)
    bonds_by_id = repo.get_by_ids([item.bond_id for item in payload.items])

    valid_requests: list[BatchPricingItemRequest] = []
    valid_indices: list[int] = []
    ordered_responses: list[BatchPricingItemResponse | None] = [None] * total
    failed_count = 0

    for idx, item in enumerate(payload.items):
        bond = bonds_by_id.get(item.bond_id)
        if bond is None:
            ordered_responses[idx] = BatchPricingItemResponse(
                index=idx,
                item_id=item.item_id,
                bond_id=item.bond_id,
                status="error",
                error_code="BondNotFound",
                error_message=f"Bond {item.bond_id} not found",
            )
            failed_count += 1
        else:
            valid_indices.append(idx)
            valid_requests.append(
                BatchPricingItemRequest(
                    item_id=item.item_id,
                    bond=bond,
                    settlement_date=item.settlement_date,
                    annual_yield=item.annual_yield,
                    include_risk_metrics=item.include_risk_metrics,
                )
            )

    succeeded_count = 0
    if valid_requests:
        batch_result = price_bond_batch(valid_requests, use_cache=payload.use_cache)
        succeeded_count = batch_result.succeeded_count
        failed_count += batch_result.failed_count
        for pos, res_item in enumerate(batch_result.items):
            orig_idx = valid_indices[pos]
            mapped = BatchPricingItemResponse.from_domain(res_item)
            ordered_responses[orig_idx] = mapped.model_copy(update={"index": orig_idx})

    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    final_items = [item for item in ordered_responses if item is not None]
    return BatchPricingResponse(
        total_items=total,
        succeeded_count=succeeded_count,
        failed_count=failed_count,
        elapsed_ms=elapsed_ms,
        items=final_items,
    )
