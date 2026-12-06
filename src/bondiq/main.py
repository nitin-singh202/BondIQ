"""FastAPI application factory and ASGI entrypoint."""

import logging
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from bondiq import __version__
from bondiq.api.analytics import router as analytics_router
from bondiq.api.bonds import router as bonds_router
from bondiq.api.curves import router as curves_router
from bondiq.api.health import router as health_router
from bondiq.api.market_data import router as market_data_router
from bondiq.api.market_valuation import router as market_valuation_router
from bondiq.api.pricing import router as pricing_router
from bondiq.api.spreads import router as spreads_router
from bondiq.config import Settings, get_settings
from bondiq.core.logging import configure_logging
from bondiq.database import create_db_engine, create_session_factory

logger = logging.getLogger(__name__)


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create and configure the FastAPI application instance."""

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        resolved_settings = settings or get_settings()
        configure_logging(resolved_settings.log_level)

        engine = create_db_engine(resolved_settings)
        session_factory = create_session_factory(engine)

        application.state.settings = resolved_settings
        application.state.engine = engine
        application.state.session_factory = session_factory

        logger.info(
            "Starting %s v%s in %s mode (database=%s)",
            resolved_settings.app_name,
            resolved_settings.app_version,
            resolved_settings.environment,
            resolved_settings.safe_database_target,
        )
        try:
            yield
        finally:
            logger.info("Shutting down %s", resolved_settings.app_name)
            engine.dispose()

    effective_env = (
        settings.environment
        if settings is not None
        else os.getenv("ENVIRONMENT", "development").strip().lower()
    )
    is_production = effective_env == "production"

    application = FastAPI(
        title=settings.app_name if settings else "bondiq-api",
        version=settings.app_version if settings else __version__,
        lifespan=lifespan,
        docs_url=None if is_production else "/docs",
        redoc_url=None if is_production else "/redoc",
        openapi_url=None if is_production else "/openapi.json",
    )

    effective_cors_origins = (
        settings.parsed_cors_origins
        if settings is not None
        else [
            origin.strip()
            for origin in os.getenv(
                "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
            ).split(",")
            if origin.strip() and origin.strip() != "*"
        ]
    )
    if effective_cors_origins:
        application.add_middleware(
            CORSMiddleware,
            allow_origins=effective_cors_origins,
            allow_credentials=False,
            allow_methods=["GET", "POST", "OPTIONS"],
            allow_headers=["Content-Type", "Accept"],
        )

    @application.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.exception(
            "Unhandled server error on %s %s",
            request.method,
            request.url.path,
        )
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"detail": "Internal server error"},
        )
    application.include_router(health_router)
    application.include_router(bonds_router)
    application.include_router(pricing_router)
    application.include_router(analytics_router)
    application.include_router(market_data_router)
    application.include_router(curves_router)
    application.include_router(spreads_router)
    application.include_router(market_valuation_router)
    return application


app = create_app()
