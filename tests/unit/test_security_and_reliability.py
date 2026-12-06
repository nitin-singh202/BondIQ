"""Regression tests for M7 security and reliability hardening."""

from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

from bondiq.config import Settings
from bondiq.dependencies import get_db
from bondiq.main import create_app


def _test_settings(*, environment: str = "development") -> Settings:
    return Settings(
        environment=environment,  # type: ignore[arg-type]
        postgres_host="localhost",
        postgres_port=5432,
        postgres_db="bondiq_test",
        postgres_user="bondiq_user",
        postgres_password="test_secret_password",
    )


def test_production_mode_disables_openapi_and_docs_endpoints() -> None:
    prod_app = create_app(settings=_test_settings(environment="production"))
    with TestClient(prod_app) as client:
        assert client.get("/docs").status_code == 404
        assert client.get("/redoc").status_code == 404
        assert client.get("/openapi.json").status_code == 404

    dev_app = create_app(settings=_test_settings(environment="development"))
    with TestClient(dev_app) as client:
        assert client.get("/docs").status_code == 200
        assert client.get("/openapi.json").status_code == 200


def test_unhandled_exception_returns_sanitized_500_without_stack_trace() -> None:
    app = create_app(settings=_test_settings(environment="production"))

    @app.get("/_test_boom")
    def _boom() -> None:
        raise RuntimeError("sensitive internal connection detail: secret_token_123")

    with TestClient(app, raise_server_exceptions=False) as client:
        resp = client.get("/_test_boom")
        assert resp.status_code == 500
        assert resp.json() == {"detail": "Internal server error"}
        assert "secret_token_123" not in resp.text
        assert "Traceback" not in resp.text


def test_get_db_rolls_back_and_closes_session_on_exception() -> None:
    mock_session = MagicMock()
    mock_factory = MagicMock(return_value=mock_session)
    fake_request = SimpleNamespace(
        app=SimpleNamespace(state=SimpleNamespace(session_factory=mock_factory))
    )

    gen = get_db(fake_request)  # type: ignore[arg-type]
    yielded = next(gen)
    assert yielded is mock_session

    with pytest.raises(ValueError, match="boom"):
        gen.throw(ValueError("boom"))

    mock_session.rollback.assert_called_once()
    mock_session.close.assert_called_once()


def test_cors_allows_configured_origin_and_blocks_unconfigured_origin() -> None:
    prod_settings = Settings(
        environment="production",
        postgres_host="localhost",
        postgres_port=5432,
        postgres_db="bondiq_test",
        postgres_user="bondiq_user",
        postgres_password="test_secret_password",
        cors_origins="https://bondiq-ui.vercel.app",
    )
    app = create_app(settings=prod_settings)
    with TestClient(app) as client:
        # Allowed configured origin
        ok_resp = client.get("/health", headers={"Origin": "https://bondiq-ui.vercel.app"})
        assert ok_resp.status_code == 200
        assert ok_resp.headers.get("access-control-allow-origin") == "https://bondiq-ui.vercel.app"

        # Unconfigured origin receives no CORS allow header
        blocked_resp = client.get("/health", headers={"Origin": "https://evil.example.com"})
        assert blocked_resp.status_code == 200
        assert "access-control-allow-origin" not in blocked_resp.headers

        # Preflight OPTIONS request
        preflight = client.options(
            "/api/v1/pricing/price",
            headers={
                "Origin": "https://bondiq-ui.vercel.app",
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "Content-Type",
            },
        )
        assert preflight.status_code == 200
        assert preflight.headers.get("access-control-allow-origin") == "https://bondiq-ui.vercel.app"
