"""Tests for application configuration validation and secret handling."""

import pytest
from pydantic import ValidationError
from tests.conftest import build_test_settings

from bondiq.config import Settings


def test_valid_settings_load_correctly() -> None:
    """Valid configuration builds the expected PostgreSQL URL and safe target."""
    settings = build_test_settings(
        postgres_host="db.internal",
        postgres_port=5433,
        postgres_db="bondiq_prod",
        postgres_user="svc_user",
        postgres_password="s3cr3t!value",
        log_level="debug",
    )

    assert settings.log_level == "DEBUG"
    assert settings.safe_database_target == "db.internal:5433/bondiq_prod"
    url = settings.sqlalchemy_database_url
    assert url.drivername == "postgresql+psycopg"
    assert url.host == "db.internal"
    assert url.port == 5433
    assert url.database == "bondiq_prod"
    assert url.username == "svc_user"


def test_missing_required_credentials_fail_clearly(monkeypatch: pytest.MonkeyPatch) -> None:
    """Missing required database credentials raise a Pydantic ValidationError."""
    for key in (
        "POSTGRES_USER",
        "POSTGRES_PASSWORD",
        "POSTGRES_HOST",
        "POSTGRES_PORT",
        "POSTGRES_DB",
    ):
        monkeypatch.delenv(key, raising=False)

    with pytest.raises(ValidationError) as exc_info:
        Settings(_env_file=None)

    error_text = str(exc_info.value)
    assert "postgres_user" in error_text
    assert "postgres_password" in error_text


@pytest.mark.parametrize(
    "field,value",
    [
        ("postgres_host", "   "),
        ("postgres_db", ""),
        ("postgres_user", "  "),
        ("postgres_password", "   "),
        ("postgres_port", 0),
        ("postgres_port", 70000),
        ("log_level", "VERBOSE"),
        ("db_pool_size", 0),
        ("db_pool_timeout", 0),
    ],
)
def test_invalid_configuration_values_are_rejected(field: str, value: object) -> None:
    """Invalid or blank configuration values fail validation."""
    with pytest.raises(ValidationError):
        build_test_settings(**{field: value})


def test_sensitive_values_not_exposed_in_repr_or_safe_target() -> None:
    """Passwords must never appear in string representations or safe log targets."""
    secret = "ultra_secret_db_pw_123"
    settings = build_test_settings(postgres_password=secret)

    assert secret not in repr(settings)
    assert secret not in str(settings)
    assert secret not in settings.safe_database_target
    assert "bondiq_user" not in settings.safe_database_target


def test_sslmode_and_special_character_credentials_url() -> None:
    """Verify sslmode query param and safe URL encoding of special credential characters."""
    default_settings = build_test_settings()
    assert default_settings.postgres_sslmode == "prefer"
    assert default_settings.sqlalchemy_database_url.query == {"sslmode": "prefer"}

    neon_settings = build_test_settings(
        postgres_user="user@domain",
        postgres_password="p@ss:w/o?r#d",
        postgres_sslmode="require",
    )
    url = neon_settings.sqlalchemy_database_url
    assert url.query == {"sslmode": "require"}
    assert url.username == "user@domain"
    assert url.password == "p@ss:w/o?r#d"
    rendered = url.render_as_string(hide_password=False)
    assert "sslmode=require" in rendered
    assert "p%40ss%3Aw%2Fo%3Fr%23d" in rendered


def test_cors_origins_parsing_and_wildcard_rejection() -> None:
    """Verify explicit CORS origins parsing and rejection of wildcard '*'."""
    settings = build_test_settings(
        cors_origins="https://bondiq.vercel.app, http://localhost:5173 "
    )
    assert settings.parsed_cors_origins == [
        "https://bondiq.vercel.app",
        "http://localhost:5173",
    ]

    with pytest.raises(ValidationError):
        build_test_settings(cors_origins="*")
