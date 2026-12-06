"""Tests for health and readiness endpoints."""

from collections.abc import Generator
from unittest.mock import MagicMock

from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from bondiq.config import Settings
from bondiq.dependencies import get_db
from bondiq.main import create_app


def test_health_endpoint_returns_expected_metadata(unit_settings: Settings) -> None:
    """GET /health returns HTTP 200 with service metadata and no secrets."""
    app = create_app(settings=unit_settings)
    with TestClient(app) as client:
        response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "service": "bondiq-api",
        "version": "0.1.0",
    }
    raw_body = response.text
    assert "unit_test_secret_value" not in raw_body
    assert "postgresql" not in raw_body


def test_readiness_endpoint_succeeds_when_db_responds(unit_settings: Settings) -> None:
    """GET /health/ready returns HTTP 200 when the database query succeeds."""
    app = create_app(settings=unit_settings)
    mock_session = MagicMock()
    mock_session.execute.return_value = 1

    def override_db() -> Generator[MagicMock, None, None]:
        yield mock_session

    app.dependency_overrides[get_db] = override_db
    with TestClient(app) as client:
        response = client.get("/health/ready")

    assert response.status_code == 200
    assert response.json() == {"status": "ready", "database": "connected"}
    mock_session.execute.assert_called_once()


def test_readiness_endpoint_handles_sqlalchemy_failure_without_leaking_secrets(
    unit_settings: Settings,
) -> None:
    """GET /health/ready returns HTTP 503 and hides connection details on DB errors."""
    app = create_app(settings=unit_settings)
    mock_session = MagicMock()
    mock_session.execute.side_effect = OperationalError(
        "SELECT 1",
        {},
        Exception("connection to postgresql://bondiq_user:unit_test_secret_value@localhost failed"),
    )

    def override_db() -> Generator[MagicMock, None, None]:
        yield mock_session

    app.dependency_overrides[get_db] = override_db
    with TestClient(app) as client:
        response = client.get("/health/ready")

    assert response.status_code == 503
    assert response.json() == {"status": "unavailable", "database": "unreachable"}
    assert "unit_test_secret_value" not in response.text
    assert "OperationalError" not in response.text
    assert "postgresql" not in response.text


def test_readiness_endpoint_handles_unexpected_exception(unit_settings: Settings) -> None:
    """GET /health/ready returns controlled 503 on unexpected exceptions."""
    app = create_app(settings=unit_settings)
    mock_session = MagicMock()
    mock_session.execute.side_effect = RuntimeError("internal driver crash")

    def override_db() -> Generator[MagicMock, None, None]:
        yield mock_session

    app.dependency_overrides[get_db] = override_db
    with TestClient(app) as client:
        response = client.get("/health/ready")

    assert response.status_code == 503
    assert response.json() == {"status": "unavailable", "database": "unreachable"}
    assert "RuntimeError" not in response.text
    assert "internal driver crash" not in response.text


def test_lifespan_initializes_and_disposes_engine(unit_settings: Settings) -> None:
    """Application startup creates engine/session_factory and shutdown disposes engine."""
    app = create_app(settings=unit_settings)
    with TestClient(app) as client:
        assert hasattr(app.state, "engine")
        assert hasattr(app.state, "session_factory")
        assert client.get("/health").status_code == 200

    # After exiting TestClient context, pool should be disposed cleanly
    assert app.state.engine.pool.checkedout() == 0
