"""Financial domain enumerations."""

from enum import Enum


class CouponFrequency(str, Enum):
    """Supported contractual coupon payment frequencies."""

    ANNUAL = "ANNUAL"
    SEMIANNUAL = "SEMIANNUAL"
    QUARTERLY = "QUARTERLY"
    MONTHLY = "MONTHLY"

    @property
    def payments_per_year(self) -> int:
        """Return the number of coupon periods per year."""
        return _FREQUENCY_TO_PAYMENTS[self]

    @property
    def months_per_period(self) -> int:
        """Return the number of calendar months per regular coupon period."""
        return 12 // self.payments_per_year


_FREQUENCY_TO_PAYMENTS: dict[CouponFrequency, int] = {
    CouponFrequency.ANNUAL: 1,
    CouponFrequency.SEMIANNUAL: 2,
    CouponFrequency.QUARTERLY: 4,
    CouponFrequency.MONTHLY: 12,
}


class DayCountConvention(str, Enum):
    """Supported day-count conventions."""

    ACT_360 = "ACT/360"
    ACT_365_FIXED = "ACT/365_FIXED"
    ACT_ACT_ISDA = "ACT/ACT_ISDA"
    ACT_ACT_ICMA = "ACT/ACT_ICMA"
    THIRTY_360_US = "30/360_US"
    THIRTY_E_360 = "30E/360"
    THIRTY_E_360_ISDA = "30E/360_ISDA"


class BusinessDayConvention(str, Enum):
    """Business-day adjustment conventions (recorded as metadata in Milestone 2)."""

    UNADJUSTED = "UNADJUSTED"
    FOLLOWING = "FOLLOWING"
    MODIFIED_FOLLOWING = "MODIFIED_FOLLOWING"
    PRECEDING = "PRECEDING"
    MODIFIED_PRECEDING = "MODIFIED_PRECEDING"


class ScheduleGenerationRule(str, Enum):
    """Direction used to generate contractual coupon schedules."""

    FORWARD = "FORWARD"
    BACKWARD = "BACKWARD"


class StubPolicy(str, Enum):
    """Policy for handling irregular initial or final coupon periods."""

    SHORT = "SHORT"
    LONG = "LONG"


class StubType(str, Enum):
    """Classification of an individual coupon period stub."""

    NONE = "NONE"
    SHORT_FIRST = "SHORT_FIRST"
    LONG_FIRST = "LONG_FIRST"
    SHORT_FINAL = "SHORT_FINAL"
    LONG_FINAL = "LONG_FINAL"


class CashFlowType(str, Enum):
    """Classification of a deterministic cash-flow event."""

    COUPON = "COUPON"
    PRINCIPAL = "PRINCIPAL"
    COUPON_AND_PRINCIPAL = "COUPON_AND_PRINCIPAL"
