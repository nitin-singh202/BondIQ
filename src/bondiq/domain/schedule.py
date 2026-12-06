"""Coupon schedule domain models."""

from dataclasses import dataclass
from datetime import date
from uuid import UUID

from bondiq.domain.enums import CouponFrequency, ScheduleGenerationRule, StubType


@dataclass(frozen=True, slots=True)
class ReferencePeriod:
    """Reference coupon period used by ACT/ACT ICMA day-count calculations."""

    start_date: date
    end_date: date
    frequency: CouponFrequency


@dataclass(frozen=True, slots=True)
class CouponPeriod:
    """A single contractual coupon accrual and payment period."""

    period_number: int
    accrual_start: date
    accrual_end: date
    contractual_coupon_date: date
    payment_date: date
    is_stub: bool
    stub_type: StubType
    reference_periods: tuple[ReferencePeriod, ...]
    dates_unadjusted: bool = True


@dataclass(frozen=True, slots=True)
class CouponSchedule:
    """Complete deterministic contractual coupon schedule for a bond."""

    bond_id: UUID | str
    periods: tuple[CouponPeriod, ...]
    generation_rule: ScheduleGenerationRule
    end_of_month_rule: bool
    dates_unadjusted: bool = True
