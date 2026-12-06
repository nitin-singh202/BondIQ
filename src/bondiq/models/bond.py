"""SQLAlchemy ORM model for persisted bond instruments."""

from datetime import date, datetime
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import Boolean, CheckConstraint, Date, DateTime, Numeric, String, func
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from bondiq.models.base import Base


class BondInstrumentRecord(Base):
    """PostgreSQL persistence model for BondInstrument."""

    __tablename__ = "bond_instruments"
    __table_args__ = (
        CheckConstraint("face_value > 0", name="face_value_positive"),
        CheckConstraint("coupon_rate >= 0", name="coupon_rate_non_negative"),
        CheckConstraint("issue_date < maturity_date", name="issue_before_maturity"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    isin: Mapped[str | None] = mapped_column(String(12), unique=True, nullable=True, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    face_value: Mapped[Decimal] = mapped_column(Numeric(20, 6), nullable=False)
    coupon_rate: Mapped[Decimal] = mapped_column(Numeric(12, 8), nullable=False)
    coupon_frequency: Mapped[str] = mapped_column(String(32), nullable=False)
    issue_date: Mapped[date] = mapped_column(Date, nullable=False)
    maturity_date: Mapped[date] = mapped_column(Date, nullable=False)
    day_count_convention: Mapped[str] = mapped_column(String(32), nullable=False)
    business_day_convention: Mapped[str] = mapped_column(String(32), nullable=False)
    end_of_month_rule: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    schedule_generation_rule: Mapped[str] = mapped_column(String(32), nullable=False)
    stub_policy: Mapped[str] = mapped_column(String(16), nullable=False, default="SHORT")
    first_coupon_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    last_coupon_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )
