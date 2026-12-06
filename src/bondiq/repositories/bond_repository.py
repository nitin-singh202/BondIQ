"""Repository for persisting and retrieving BondInstrument entities."""

from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from bondiq.domain import (
    BondInstrument,
    BondValidationError,
    BusinessDayConvention,
    CouponFrequency,
    DayCountConvention,
    ScheduleGenerationRule,
    StubPolicy,
)
from bondiq.models.bond import BondInstrumentRecord


class DuplicateBondError(BondValidationError):
    """Raised when attempting to persist a bond with an existing unique identifier (e.g. ISIN)."""


class BondRepository:
    """Data-access repository mapping between BondInstrument and BondInstrumentRecord."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create(self, bond: BondInstrument) -> BondInstrument:
        """Persist a new BondInstrument and return the saved domain entity."""
        record = self._to_record(bond)
        self._session.add(record)
        try:
            self._session.commit()
        except IntegrityError as exc:
            self._session.rollback()
            raise DuplicateBondError(
                "A bond instrument with the provided ISIN already exists"
            ) from exc
        self._session.refresh(record)
        return self._to_domain(record)

    def get_by_id(self, bond_id: UUID) -> BondInstrument | None:
        """Retrieve a BondInstrument by its UUID, or None if not found."""
        record = self._session.get(BondInstrumentRecord, bond_id)
        if record is None:
            return None
        return self._to_domain(record)

    def get_by_ids(self, bond_ids: Sequence[UUID]) -> dict[UUID, BondInstrument]:
        """Retrieve multiple BondInstruments by UUID in a single query."""
        unique_ids = list(dict.fromkeys(bond_ids))
        if not unique_ids:
            return {}
        stmt = select(BondInstrumentRecord).where(BondInstrumentRecord.id.in_(unique_ids))
        records = self._session.scalars(stmt).all()
        return {record.id: self._to_domain(record) for record in records}

    @staticmethod
    def _to_record(bond: BondInstrument) -> BondInstrumentRecord:
        bond_uuid = bond.bond_id if isinstance(bond.bond_id, UUID) else UUID(str(bond.bond_id))
        return BondInstrumentRecord(
            id=bond_uuid,
            isin=bond.isin,
            name=bond.name,
            currency=bond.currency,
            face_value=bond.face_value,
            coupon_rate=bond.coupon_rate,
            coupon_frequency=bond.coupon_frequency.value,
            issue_date=bond.issue_date,
            maturity_date=bond.maturity_date,
            day_count_convention=bond.day_count_convention.value,
            business_day_convention=bond.business_day_convention.value,
            end_of_month_rule=bond.end_of_month_rule,
            schedule_generation_rule=bond.schedule_generation_rule.value,
            stub_policy=bond.stub_policy.value,
            first_coupon_date=bond.first_coupon_date,
            last_coupon_date=bond.last_coupon_date,
        )

    @staticmethod
    def _to_domain(record: BondInstrumentRecord) -> BondInstrument:
        return BondInstrument(
            bond_id=record.id,
            isin=record.isin,
            name=record.name,
            currency=record.currency,
            face_value=record.face_value,
            coupon_rate=record.coupon_rate,
            coupon_frequency=CouponFrequency(record.coupon_frequency),
            issue_date=record.issue_date,
            maturity_date=record.maturity_date,
            day_count_convention=DayCountConvention(record.day_count_convention),
            business_day_convention=BusinessDayConvention(record.business_day_convention),
            end_of_month_rule=record.end_of_month_rule,
            schedule_generation_rule=ScheduleGenerationRule(record.schedule_generation_rule),
            stub_policy=StubPolicy(record.stub_policy),
            first_coupon_date=record.first_coupon_date,
            last_coupon_date=record.last_coupon_date,
        )
