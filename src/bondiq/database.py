"""Database engine, session factory, and connectivity helpers."""

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from bondiq.config import Settings


def create_db_engine(settings: Settings) -> Engine:
    """Create a pooled SQLAlchemy engine for PostgreSQL."""
    url = settings.sqlalchemy_database_url
    if not url.drivername.startswith("postgresql"):
        raise ValueError(f"Unsupported database dialect: {url.drivername}")

    return create_engine(
        url,
        pool_size=settings.db_pool_size,
        max_overflow=settings.db_max_overflow,
        pool_timeout=settings.db_pool_timeout,
        pool_recycle=settings.db_pool_recycle,
        pool_pre_ping=True,
    )


def create_session_factory(engine: Engine) -> sessionmaker[Session]:
    """Create a SQLAlchemy session factory bound to the given engine."""
    return sessionmaker(
        bind=engine,
        autocommit=False,
        autoflush=False,
        expire_on_commit=False,
    )


def check_database_connection(session: Session) -> None:
    """Verify database connectivity with a lightweight query."""
    session.execute(text("SELECT 1"))
