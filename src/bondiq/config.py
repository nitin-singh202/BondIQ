"""Application configuration loaded from environment variables."""

from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL

VALID_LOG_LEVELS = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}


class Settings(BaseSettings):
    """Typed application settings validated at startup."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "bondiq-api"
    app_version: str = "0.1.0"
    environment: Literal["development", "test", "production"] = "development"
    log_level: str = "INFO"

    postgres_host: str = Field(default="localhost", min_length=1)
    postgres_port: int = Field(default=5432, ge=1, le=65535)
    postgres_db: str = Field(default="bondiq", min_length=1)
    postgres_user: str = Field(min_length=1)
    postgres_password: SecretStr
    postgres_sslmode: Literal[
        "disable", "allow", "prefer", "require", "verify-ca", "verify-full"
    ] = "prefer"

    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    db_pool_size: int = Field(default=5, ge=1, le=100)
    db_max_overflow: int = Field(default=10, ge=0, le=100)
    db_pool_timeout: int = Field(default=30, ge=1, le=300)
    db_pool_recycle: int = Field(default=1800, ge=60)

    @field_validator("log_level")
    @classmethod
    def validate_log_level(cls, value: str) -> str:
        """Normalize and validate the configured log level."""
        normalized = value.strip().upper()
        if normalized not in VALID_LOG_LEVELS:
            raise ValueError(
                f"Invalid log_level '{value}'. Expected one of: {sorted(VALID_LOG_LEVELS)}"
            )
        return normalized

    @field_validator("postgres_password")
    @classmethod
    def validate_postgres_password(cls, value: SecretStr) -> SecretStr:
        """Ensure the database password is not empty."""
        if not value.get_secret_value().strip():
            raise ValueError("postgres_password must not be empty")
        return value

    @field_validator("postgres_host", "postgres_db", "postgres_user")
    @classmethod
    def validate_non_empty_trimmed(cls, value: str) -> str:
        """Ensure required string fields are not whitespace-only."""
        trimmed = value.strip()
        if not trimmed:
            raise ValueError("Configuration value must not be blank")
        return trimmed

    @field_validator("cors_origins")
    @classmethod
    def validate_cors_origins(cls, value: str) -> str:
        """Reject wildcard CORS origins and validate non-empty origin entries."""
        origins = [item.strip() for item in value.split(",") if item.strip()]
        if any(origin == "*" for origin in origins):
            raise ValueError("Wildcard '*' is not permitted in cors_origins")
        return ",".join(origins)

    @property
    def parsed_cors_origins(self) -> list[str]:
        """Return validated list of explicit CORS origins."""
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]

    @property
    def sqlalchemy_database_url(self) -> URL:
        """Build a SQLAlchemy PostgreSQL URL safely without raw string interpolation."""
        return URL.create(
            drivername="postgresql+psycopg",
            username=self.postgres_user,
            password=self.postgres_password.get_secret_value(),
            host=self.postgres_host,
            port=self.postgres_port,
            database=self.postgres_db,
            query={"sslmode": self.postgres_sslmode},
        )

    @property
    def safe_database_target(self) -> str:
        """Return non-sensitive database host, port, and database name for logging."""
        return f"{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
