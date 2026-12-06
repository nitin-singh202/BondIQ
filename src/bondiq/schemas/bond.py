"""Pydantic v2 API request and response schemas for bond endpoints."""

from datetime import date
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field

from bondiq.domain import (
    BusinessDayConvention,
    CashFlow,
    CashFlowType,
    CouponFrequency,
    CouponSchedule,
    DayCountConvention,
    ScheduleGenerationRule,
    StubPolicy,
    StubType,
)


class BondCreateRequest(BaseModel):
    """Request payload to create and persist a bond instrument."""

    isin: str | None = Field(default=None, max_length=12)
    name: str = Field(min_length=1, max_length=255)
    currency: str = Field(min_length=3, max_length=3)
    face_value: Decimal
    coupon_rate: Decimal
    coupon_frequency: CouponFrequency
    issue_date: date
    maturity_date: date
    day_count_convention: DayCountConvention
    business_day_convention: BusinessDayConvention = BusinessDayConvention.UNADJUSTED
    end_of_month_rule: bool = False
    schedule_generation_rule: ScheduleGenerationRule = ScheduleGenerationRule.BACKWARD
    stub_policy: StubPolicy = StubPolicy.SHORT
    first_coupon_date: date | None = None
    last_coupon_date: date | None = None


class BondResponse(BaseModel):
    """Response representation of a persisted bond instrument."""

    bond_id: UUID
    isin: str | None
    name: str
    currency: str
    face_value: Decimal
    coupon_rate: Decimal
    coupon_frequency: CouponFrequency
    issue_date: date
    maturity_date: date
    day_count_convention: DayCountConvention
    business_day_convention: BusinessDayConvention
    end_of_month_rule: bool
    schedule_generation_rule: ScheduleGenerationRule
    stub_policy: StubPolicy
    first_coupon_date: date | None
    last_coupon_date: date | None


class ReferencePeriodResponse(BaseModel):
    """API schema for an ICMA reference period."""

    start_date: date
    end_date: date
    frequency: CouponFrequency


class CouponPeriodResponse(BaseModel):
    """API schema for a single coupon period."""

    period_number: int
    accrual_start: date
    accrual_end: date
    contractual_coupon_date: date
    payment_date: date
    is_stub: bool
    stub_type: StubType
    reference_periods: list[ReferencePeriodResponse]
    dates_unadjusted: bool


class CouponScheduleResponse(BaseModel):
    """API schema for a complete bond coupon schedule."""

    bond_id: UUID
    generation_rule: ScheduleGenerationRule
    end_of_month_rule: bool
    dates_unadjusted: bool
    periods: list[CouponPeriodResponse]

    @classmethod
    def from_domain(cls, schedule: CouponSchedule) -> "CouponScheduleResponse":
        """Map a domain CouponSchedule to its API response schema."""
        return cls(
            bond_id=UUID(str(schedule.bond_id)),
            generation_rule=schedule.generation_rule,
            end_of_month_rule=schedule.end_of_month_rule,
            dates_unadjusted=schedule.dates_unadjusted,
            periods=[
                CouponPeriodResponse(
                    period_number=p.period_number,
                    accrual_start=p.accrual_start,
                    accrual_end=p.accrual_end,
                    contractual_coupon_date=p.contractual_coupon_date,
                    payment_date=p.payment_date,
                    is_stub=p.is_stub,
                    stub_type=p.stub_type,
                    reference_periods=[
                        ReferencePeriodResponse(
                            start_date=r.start_date,
                            end_date=r.end_date,
                            frequency=r.frequency,
                        )
                        for r in p.reference_periods
                    ],
                    dates_unadjusted=p.dates_unadjusted,
                )
                for p in schedule.periods
            ],
        )


class CashFlowItemResponse(BaseModel):
    """API schema for a single cash-flow event."""

    period_number: int
    accrual_start: date
    accrual_end: date
    payment_date: date
    year_fraction: Decimal
    unrounded_coupon_amount: Decimal
    coupon_amount: Decimal
    principal_amount: Decimal
    total_amount: Decimal
    currency: str
    cash_flow_type: CashFlowType
    dates_unadjusted: bool


class CashFlowsResponse(BaseModel):
    """API schema for deterministic bond cash flows."""

    bond_id: UUID
    currency: str
    dates_unadjusted: bool
    cash_flows: list[CashFlowItemResponse]

    @classmethod
    def from_domain(
        cls, bond_id: UUID, currency: str, cash_flows: list[CashFlow]
    ) -> "CashFlowsResponse":
        """Map domain CashFlow objects to their API response schema."""
        return cls(
            bond_id=bond_id,
            currency=currency,
            dates_unadjusted=all(cf.dates_unadjusted for cf in cash_flows),
            cash_flows=[
                CashFlowItemResponse(
                    period_number=cf.period_number,
                    accrual_start=cf.accrual_start,
                    accrual_end=cf.accrual_end,
                    payment_date=cf.payment_date,
                    year_fraction=cf.year_fraction,
                    unrounded_coupon_amount=cf.unrounded_coupon_amount,
                    coupon_amount=cf.coupon_amount,
                    principal_amount=cf.principal_amount,
                    total_amount=cf.total_amount,
                    currency=cf.currency,
                    cash_flow_type=cf.cash_flow_type,
                    dates_unadjusted=cf.dates_unadjusted,
                )
                for cf in cash_flows
            ],
        )
