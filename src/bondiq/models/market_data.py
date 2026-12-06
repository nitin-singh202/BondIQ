"""SQLAlchemy ORM models for market data sources, observations, curves, spreads, and snapshots."""

from datetime import date, datetime
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import (
    JSON,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from bondiq.models.base import Base


class MarketDataSourceRecord(Base):
    """Persisted market data source provenance."""

    __tablename__ = "market_data_sources"
    __table_args__ = (
        UniqueConstraint("source_name", "dataset_version", name="uq_source_name_version"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    source_name: Mapped[str] = mapped_column(String(128), nullable=False)
    source_type: Mapped[str] = mapped_column(String(32), nullable=False)
    provider: Mapped[str] = mapped_column(String(128), nullable=False)
    source_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    data_timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    market: Mapped[str] = mapped_column(String(32), nullable=False)
    dataset_version: Mapped[str] = mapped_column(String(64), nullable=False)
    description: Mapped[str] = mapped_column(String(512), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class MarketDataObservationRecord(Base):
    """Persisted normalized market data observation."""

    __tablename__ = "market_data_observations"
    __table_args__ = (
        UniqueConstraint(
            "source_id",
            "dataset_version",
            "instrument_id",
            "observation_date",
            "maturity_date",
            name="uq_obs_source_ver_inst_dates",
        ),
        CheckConstraint("tenor_years > 0", name="obs_tenor_positive"),
        CheckConstraint("maturity_date > observation_date", name="obs_maturity_after_obs"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    source_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("market_data_sources.id"), nullable=False, index=True
    )
    dataset_version: Mapped[str] = mapped_column(String(64), nullable=False)
    instrument_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    instrument_type: Mapped[str] = mapped_column(String(64), nullable=False)
    observation_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    tenor_years: Mapped[Decimal] = mapped_column(Numeric(10, 6), nullable=False)
    maturity_date: Mapped[date] = mapped_column(Date, nullable=False)
    observed_value: Mapped[Decimal] = mapped_column(Numeric(16, 8), nullable=False)
    normalized_decimal_value: Mapped[Decimal] = mapped_column(Numeric(16, 8), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, index=True)
    unit: Mapped[str] = mapped_column(String(32), nullable=False)
    data_timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ingestion_timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    quality_status: Mapped[str] = mapped_column(String(16), nullable=False, index=True)


class YieldCurveRecord(Base):
    """Persisted immutable reference yield curve header."""

    __tablename__ = "yield_curves"
    __table_args__ = (
        UniqueConstraint(
            "curve_name", "curve_version", "valuation_date", name="uq_curve_name_ver_date"
        ),
        CheckConstraint("curve_version >= 1", name="curve_version_positive"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    curve_name: Mapped[str] = mapped_column(String(128), nullable=False)
    curve_version: Mapped[int] = mapped_column(Integer, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, index=True)
    market: Mapped[str] = mapped_column(String(32), nullable=False)
    curve_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    yield_semantics: Mapped[str] = mapped_column(String(32), nullable=False)
    valuation_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    source_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("market_data_sources.id"), nullable=False
    )
    construction_method: Mapped[str] = mapped_column(String(32), nullable=False)
    compounding_convention: Mapped[str] = mapped_column(String(32), nullable=False)
    day_count_convention: Mapped[str] = mapped_column(String(32), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    nodes: Mapped[list["YieldCurveNodeRecord"]] = relationship(
        back_populates="curve",
        cascade="all, delete-orphan",
        order_by="YieldCurveNodeRecord.maturity_date",
    )


class YieldCurveNodeRecord(Base):
    """Persisted node belonging to a YieldCurveRecord."""

    __tablename__ = "yield_curve_nodes"
    __table_args__ = (
        UniqueConstraint("curve_id", "maturity_date", name="uq_curve_node_maturity"),
        CheckConstraint("tenor_years > 0", name="curve_node_tenor_positive"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    curve_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("yield_curves.id"), nullable=False, index=True
    )
    observation_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("market_data_observations.id"), nullable=False
    )
    source_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("market_data_sources.id"), nullable=False
    )
    tenor_years: Mapped[Decimal] = mapped_column(Numeric(10, 6), nullable=False)
    maturity_date: Mapped[date] = mapped_column(Date, nullable=False)
    yield_decimal: Mapped[Decimal] = mapped_column(Numeric(16, 8), nullable=False)

    curve: Mapped[YieldCurveRecord] = relationship(back_populates="nodes")


class CreditSpreadObservationRecord(Base):
    """Persisted credit spread observation."""

    __tablename__ = "credit_spread_observations"

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    issuer_or_bond_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    reference_curve_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("yield_curves.id"), nullable=False, index=True
    )
    observation_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    spread_bps: Mapped[Decimal] = mapped_column(Numeric(12, 4), nullable=False)
    spread_decimal: Mapped[Decimal] = mapped_column(Numeric(16, 8), nullable=False)
    spread_type: Mapped[str] = mapped_column(String(32), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    source_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("market_data_sources.id"), nullable=False
    )
    data_timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    quality_status: Mapped[str] = mapped_column(String(16), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class MarketDataSnapshotRecord(Base):
    """Persisted immutable historical market data snapshot."""

    __tablename__ = "market_data_snapshots"

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    valuation_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    quality_summary: Mapped[dict[str, int]] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class SnapshotCurveLinkRecord(Base):
    """Snapshot-to-yield-curve membership table."""

    __tablename__ = "snapshot_curve_links"

    snapshot_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("market_data_snapshots.id"), primary_key=True
    )
    curve_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("yield_curves.id"), primary_key=True
    )


class SnapshotObservationLinkRecord(Base):
    """Snapshot-to-observation membership table."""

    __tablename__ = "snapshot_observation_links"

    snapshot_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("market_data_snapshots.id"), primary_key=True
    )
    observation_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("market_data_observations.id"), primary_key=True
    )
