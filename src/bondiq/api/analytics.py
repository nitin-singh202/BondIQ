"""Quantitative scenario analysis and price-yield sensitivity API endpoints."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from bondiq.analytics import compute_price_yield_sensitivity, run_scenario_analysis
from bondiq.api.bonds import _get_bond_or_404
from bondiq.dependencies import get_db
from bondiq.domain import BondDomainError
from bondiq.schemas.analytics import (
    ScenarioAnalysisRequest,
    ScenarioAnalysisResponse,
    SensitivityAnalysisRequest,
    SensitivityProfileResponse,
)

router = APIRouter(prefix="/api/v1/analytics", tags=["analytics"])


@router.post("/scenarios", response_model=ScenarioAnalysisResponse, status_code=status.HTTP_200_OK)
def compute_scenario_analysis(
    payload: ScenarioAnalysisRequest,
    db: Annotated[Session, Depends(get_db)],
) -> ScenarioAnalysisResponse:
    """Reprice a persisted bond across deterministic parallel yield-shift scenarios."""
    bond = _get_bond_or_404(payload.bond_id, db)
    try:
        scenarios = (
            [s.to_domain() for s in payload.scenarios]
            if payload.scenarios is not None
            else None
        )
        result = run_scenario_analysis(
            bond,
            payload.settlement_date,
            payload.base_yield,
            scenarios=scenarios,
        )
    except BondDomainError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc
    return ScenarioAnalysisResponse.from_domain(result)


@router.post(
    "/sensitivity",
    response_model=SensitivityProfileResponse,
    status_code=status.HTTP_200_OK,
)
def compute_sensitivity_profile(
    payload: SensitivityAnalysisRequest,
    db: Annotated[Session, Depends(get_db)],
) -> SensitivityProfileResponse:
    """Compute a deterministic price-yield sensitivity profile for a persisted bond."""
    bond = _get_bond_or_404(payload.bond_id, db)
    try:
        result = compute_price_yield_sensitivity(
            bond,
            payload.settlement_date,
            payload.base_yield,
            shift_bps_list=payload.shift_bps_list,
            min_shift_bps=payload.min_shift_bps,
            max_shift_bps=payload.max_shift_bps,
            step_bps=payload.step_bps,
        )
    except BondDomainError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc
    return SensitivityProfileResponse.from_domain(result)
