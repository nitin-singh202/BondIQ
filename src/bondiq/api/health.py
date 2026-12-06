"""Health and readiness endpoints."""

import logging
from typing import Annotated

from fastapi import APIRouter, Depends, Request, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from bondiq.database import check_database_connection
from bondiq.dependencies import get_db

logger = logging.getLogger(__name__)

router = APIRouter(tags=["health"])


class HealthResponse(BaseModel):
    """Liveness probe response schema."""

    status: str
    service: str
    version: str


class ReadinessResponse(BaseModel):
    """Readiness probe response schema."""

    status: str
    database: str


@router.get("/health", response_model=HealthResponse, status_code=status.HTTP_200_OK)
def health_check(request: Request) -> HealthResponse:
    """Return service liveness metadata without touching external dependencies."""
    settings = request.app.state.settings
    return HealthResponse(
        status="ok",
        service=settings.app_name,
        version=settings.app_version,
    )


@router.get(
    "/health/ready",
    response_model=ReadinessResponse,
    status_code=status.HTTP_200_OK,
    responses={status.HTTP_503_SERVICE_UNAVAILABLE: {"model": ReadinessResponse}},
)
def readiness_check(
    db: Annotated[Session, Depends(get_db)],
) -> ReadinessResponse | JSONResponse:
    """Verify live PostgreSQL connectivity via a lightweight query."""
    try:
        check_database_connection(db)
    except SQLAlchemyError as exc:
        logger.error("Readiness check failed due to database error: %s", type(exc).__name__)
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"status": "unavailable", "database": "unreachable"},
        )
    except Exception as exc:
        logger.error("Readiness check failed unexpectedly: %s", type(exc).__name__)
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"status": "unavailable", "database": "unreachable"},
        )

    return ReadinessResponse(status="ready", database="connected")
