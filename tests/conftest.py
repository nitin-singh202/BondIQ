"""Shared pytest fixtures for BondIQ unit and PostgreSQL integration tests."""

import os
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from bondiq.config import Settings
from bondiq.main import create_app


def build_test_settings(**overrides: object) -> Settings:
    """Construct isolated Settings without reading a local .env file."""
    defaults: dict[str, object] = {
        "app_name": "bondiq-api",
        "app_version": "0.1.0",
        "environment": "test",
        "log_level": "WARNING",
        "postgres_host": "localhost",
        "postgres_port": 5432,
        "postgres_db": "bondiq",
        "postgres_user": "bondiq_user",
        "postgres_password": "unit_test_secret_value",
        "_env_file": None,
    }
    defaults.update(overrides)
    return Settings(**defaults)


@pytest.fixture
def unit_settings() -> Settings:
    """Return isolated settings suitable for unit tests."""
    return build_test_settings()


@pytest.fixture
def integration_settings() -> Settings:
    """Return settings pointing to the live PostgreSQL test instance."""
    overrides: dict[str, object] = {"environment": "test", "log_level": "INFO"}
    for env_key, field_name in (
        ("TEST_POSTGRES_HOST", "postgres_host"),
        ("TEST_POSTGRES_PORT", "postgres_port"),
        ("TEST_POSTGRES_DB", "postgres_db"),
        ("TEST_POSTGRES_USER", "postgres_user"),
        ("TEST_POSTGRES_PASSWORD", "postgres_password"),
    ):
        value = os.getenv(env_key)
        if value is not None:
            overrides[field_name] = int(value) if field_name == "postgres_port" else value
    return Settings(**overrides)


@pytest.fixture
def integration_client(integration_settings: Settings) -> Iterator[TestClient]:
    """Yield a TestClient wired to a live PostgreSQL database with full lifespan."""
    app = create_app(settings=integration_settings)
    with TestClient(app) as client:
        yield client
