"""PostgreSQL integration tests for BondInstrument persistence and precision."""

from datetime import date
from decimal import Decimal
from uuid import uuid4

import pytest

from bondiq.config import Settings
from bondiq.database import create_db_engine, create_session_factory
from bondiq.domain import (
    BondInstrument,
    BusinessDayConvention,
    CouponFrequency,
    DayCountConvention,
    ScheduleGenerationRule,
    StubPolicy,
)
from bondiq.repositories import BondRepository, DuplicateBondError


@pytest.mark.integration
def test_bond_persistence_roundtrip_and_unique_isin(integration_settings: Settings) -> None:
    engine = create_db_engine(integration_settings)
    session_factory = create_session_factory(engine)
    isin = f"US{uuid4().hex[:9].upper()}0"

    bond = BondInstrument(
        bond_id=uuid4(),
        isin=isin,
        name="Integration Test Treasury 4.375%",
        currency="USD",
        face_value=Decimal("1000000.125000"),
        coupon_rate=Decimal("0.04375000"),
        coupon_frequency=CouponFrequency.SEMIANNUAL,
        issue_date=date(2024, 2, 29),
        maturity_date=date(2029, 2, 28),
        day_count_convention=DayCountConvention.ACT_ACT_ICMA,
        business_day_convention=BusinessDayConvention.MODIFIED_FOLLOWING,
        end_of_month_rule=True,
        schedule_generation_rule=ScheduleGenerationRule.BACKWARD,
        stub_policy=StubPolicy.SHORT,
    )

    session = session_factory()
    try:
        repo = BondRepository(session)
        saved = repo.create(bond)
        assert saved == bond

        fetched = repo.get_by_id(bond.bond_id)  # type: ignore[arg-type]
        assert fetched == bond

        duplicate = BondInstrument(
            bond_id=uuid4(),
            isin=isin,
            name="Duplicate ISIN Bond",
            currency="USD",
            face_value=Decimal("1000"),
            coupon_rate=Decimal("0.05"),
            coupon_frequency=CouponFrequency.ANNUAL,
            issue_date=date(2024, 1, 1),
            maturity_date=date(2026, 1, 1),
            day_count_convention=DayCountConvention.ACT_360,
        )
        with pytest.raises(DuplicateBondError):
            repo.create(duplicate)
    finally:
        session.close()
        engine.dispose()
