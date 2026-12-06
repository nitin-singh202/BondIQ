"""Core BondInstrument domain entity and validation."""

import re
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from uuid import UUID

from bondiq.domain.enums import (
    BusinessDayConvention,
    CouponFrequency,
    DayCountConvention,
    ScheduleGenerationRule,
    StubPolicy,
)
from bondiq.domain.exceptions import BondValidationError

ISIN_PATTERN = re.compile(r"^[A-Z]{2}[A-Z0-9]{9}[0-9]$")

CURRENCY_PRECISION: dict[str, int] = {
    "USD": 2,
    "EUR": 2,
    "GBP": 2,
    "INR": 2,
    "JPY": 0,
    "CHF": 2,
    "CAD": 2,
    "AUD": 2,
    "SGD": 2,
    "HKD": 2,
}

SUPPORTED_CURRENCIES: frozenset[str] = frozenset(CURRENCY_PRECISION.keys())


def _validate_finite_decimal(value: object, field_name: str) -> Decimal:
    """Ensure a numeric field is a finite Decimal (never float, bool, NaN, or Inf)."""
    if isinstance(value, bool) or not isinstance(value, Decimal):
        raise BondValidationError(f"{field_name} must be a Decimal, got {type(value).__name__}")
    if not value.is_finite():
        raise BondValidationError(f"{field_name} must be finite, got {value}")
    return value


@dataclass(frozen=True, slots=True)
class BondInstrument:
    """Immutable domain representation of a fixed-rate bullet bond instrument."""

    bond_id: UUID | str
    name: str
    currency: str
    face_value: Decimal
    coupon_rate: Decimal
    coupon_frequency: CouponFrequency
    issue_date: date
    maturity_date: date
    day_count_convention: DayCountConvention
    isin: str | None = None
    business_day_convention: BusinessDayConvention = BusinessDayConvention.UNADJUSTED
    end_of_month_rule: bool = False
    schedule_generation_rule: ScheduleGenerationRule = ScheduleGenerationRule.BACKWARD
    stub_policy: StubPolicy = StubPolicy.SHORT
    first_coupon_date: date | None = None
    last_coupon_date: date | None = None

    def __post_init__(self) -> None:
        if not self.name or not self.name.strip():
            raise BondValidationError("name must not be empty")

        if self.isin is not None:
            normalized_isin = self.isin.strip().upper()
            if not ISIN_PATTERN.match(normalized_isin):
                raise BondValidationError(
                    f"Invalid ISIN '{self.isin}': expected 12-character ISO 6166 format"
                )
            object.__setattr__(self, "isin", normalized_isin)

        normalized_currency = self.currency.strip().upper() if self.currency else ""
        if normalized_currency not in SUPPORTED_CURRENCIES:
            raise BondValidationError(
                f"Unsupported currency '{self.currency}'. "
                f"Supported: {sorted(SUPPORTED_CURRENCIES)}"
            )
        object.__setattr__(self, "currency", normalized_currency)

        face_value = _validate_finite_decimal(self.face_value, "face_value")
        if face_value <= Decimal("0"):
            raise BondValidationError("face_value must be greater than zero")

        coupon_rate = _validate_finite_decimal(self.coupon_rate, "coupon_rate")
        if coupon_rate < Decimal("0"):
            raise BondValidationError("coupon_rate must be non-negative")

        if not isinstance(self.coupon_frequency, CouponFrequency):
            raise BondValidationError(
                f"Unsupported coupon_frequency: {self.coupon_frequency!r}"
            )
        if not isinstance(self.day_count_convention, DayCountConvention):
            raise BondValidationError(
                f"Unsupported day_count_convention: {self.day_count_convention!r}"
            )
        if not isinstance(self.business_day_convention, BusinessDayConvention):
            raise BondValidationError(
                f"Unsupported business_day_convention: {self.business_day_convention!r}"
            )
        if not isinstance(self.schedule_generation_rule, ScheduleGenerationRule):
            raise BondValidationError(
                f"Unsupported schedule_generation_rule: {self.schedule_generation_rule!r}"
            )
        if not isinstance(self.stub_policy, StubPolicy):
            raise BondValidationError(f"Unsupported stub_policy: {self.stub_policy!r}")

        if self.issue_date >= self.maturity_date:
            raise BondValidationError(
                f"issue_date ({self.issue_date}) must precede maturity_date ({self.maturity_date})"
            )

        if self.first_coupon_date is not None:
            if not (self.issue_date < self.first_coupon_date < self.maturity_date):
                raise BondValidationError(
                    f"first_coupon_date ({self.first_coupon_date}) must fall strictly between "
                    f"issue_date ({self.issue_date}) and maturity_date ({self.maturity_date})"
                )

        if self.last_coupon_date is not None:
            if not (self.issue_date < self.last_coupon_date < self.maturity_date):
                raise BondValidationError(
                    f"last_coupon_date ({self.last_coupon_date}) must fall strictly between "
                    f"issue_date ({self.issue_date}) and maturity_date ({self.maturity_date})"
                )

        if self.first_coupon_date is not None and self.last_coupon_date is not None:
            if self.first_coupon_date > self.last_coupon_date:
                raise BondValidationError(
                    f"first_coupon_date ({self.first_coupon_date}) cannot be after "
                    f"last_coupon_date ({self.last_coupon_date})"
                )

        if (
            self.schedule_generation_rule == ScheduleGenerationRule.FORWARD
            and self.first_coupon_date is not None
            and self.last_coupon_date is not None
        ):
            raise BondValidationError(
                "Specifying both first_coupon_date and last_coupon_date is not supported "
                "under FORWARD schedule generation"
            )
        if (
            self.schedule_generation_rule == ScheduleGenerationRule.BACKWARD
            and self.first_coupon_date is not None
            and self.last_coupon_date is not None
        ):
            raise BondValidationError(
                "Specifying both first_coupon_date and last_coupon_date is not supported "
                "under BACKWARD schedule generation"
            )
