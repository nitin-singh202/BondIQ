"""Database session lifecycle unit tests and real PostgreSQL integration tests."""

from typing import Annotated
from unittest.mock import MagicMock

import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import ProgrammingError
from sqlalchemy.orm import Session

from bondiq.config import Settings
from bondiq.database import check_database_connection, create_db_engine, create_session_factory
from bondiq.dependencies import get_db


def test_get_db_closes_session_on_success_and_error() -> None:
    """Request-scoped get_db dependency always closes the session."""
    mock_session = MagicMock(spec=Session)
    mock_factory = MagicMock(return_value=mock_session)

    test_app = FastAPI()
    test_app.state.session_factory = mock_factory

    @test_app.get("/ok")
    def ok_route(db: Annotated[Session, Depends(get_db)]) -> dict[str, str]:
        return {"ok": "true"}

    @test_app.get("/fail")
    def fail_route(db: Annotated[Session, Depends(get_db)]) -> dict[str, str]:
        raise RuntimeError("boom")

    with TestClient(test_app, raise_server_exceptions=False) as client:
        ok_resp = client.get("/ok")
        assert ok_resp.status_code == 200
        assert mock_session.close.call_count == 1

        fail_resp = client.get("/fail")
        assert fail_resp.status_code == 500
        assert mock_session.close.call_count == 2


def test_create_db_engine_rejects_non_postgresql_dialect(unit_settings: Settings) -> None:
    """Database engine creation rejects non-PostgreSQL dialects."""
    fake_settings = MagicMock(spec=Settings)
    fake_url = MagicMock()
    fake_url.drivername = "sqlite"
    fake_settings.sqlalchemy_database_url = fake_url

    with pytest.raises(ValueError, match="Unsupported database dialect"):
        create_db_engine(fake_settings)


@pytest.mark.integration
def test_postgres_connectivity_and_session_lifecycle(integration_settings: Settings) -> None:
    """Verify real PostgreSQL connection, query execution, error propagation, and cleanup."""
    engine = create_db_engine(integration_settings)
    session_factory = create_session_factory(engine)
    try:
        session = session_factory()
        try:
            check_database_connection(session)
            result = session.execute(text("SELECT 1")).scalar_one()
            assert result == 1

            with pytest.raises(ProgrammingError):
                session.execute(text("SELECT * FROM non_existent_table_bondiq_test"))
            session.rollback()
        finally:
            session.close()

        assert engine.pool.checkedout() == 0
    finally:
        engine.dispose()


@pytest.mark.integration
def test_integration_health_and_readiness_endpoints(integration_client: TestClient) -> None:
    """Verify /health and /health/ready against a live PostgreSQL instance."""
    for _ in range(3):
        health_resp = integration_client.get("/health")
        assert health_resp.status_code == 200
        assert health_resp.json() == {
            "status": "ok",
            "service": "bondiq-api",
            "version": "0.1.0",
        }

        ready_resp = integration_client.get("/health/ready")
        assert ready_resp.status_code == 200
        assert ready_resp.json() == {"status": "ready", "database": "connected"}
