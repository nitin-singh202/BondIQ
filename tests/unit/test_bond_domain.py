"""Unit tests for BondInstrument domain validation and enums."""

from datetime import date
from decimal import Decimal
from uuid import uuid4

import pytest

from bondiq.domain import (
    BondInstrument,
    BondValidationError,
    CouponFrequency,
    DayCountConvention,
    ScheduleGenerationRule,
)


def _valid_bond_kwargs() -> dict[str, object]:
    return {
        "bond_id": uuid4(),
        "isin": "US0378331005",
        "name": "Apple Inc 3.25% 2029",
        "currency": "USD",
        "face_value": Decimal("1000.00"),
        "coupon_rate": Decimal("0.0325"),
        "coupon_frequency": CouponFrequency.SEMIANNUAL,
        "issue_date": date(2024, 1, 15),
        "maturity_date": date(2029, 1, 15),
        "day_count_convention": DayCountConvention.THIRTY_360_US,
    }


def test_valid_bond_instrument_constructs_cleanly() -> None:
    """Valid bond instrument normalizes currency/ISIN and preserves Decimal values."""
    kwargs = _valid_bond_kwargs()
    kwargs["currency"] = "usd"
    kwargs["isin"] = "us0378331005"
    bond = BondInstrument(**kwargs)

    assert bond.currency == "USD"
    assert bond.isin == "US0378331005"
    assert bond.face_value == Decimal("1000.00")
    assert bond.coupon_rate == Decimal("0.0325")
    assert bond.coupon_frequency.payments_per_year == 2


def test_zero_coupon_rate_is_allowed() -> None:
    """Zero-coupon bonds (coupon_rate == 0) are valid."""
    kwargs = _valid_bond_kwargs()
    kwargs["coupon_rate"] = Decimal("0")
    bond = BondInstrument(**kwargs)
    assert bond.coupon_rate == Decimal("0")


@pytest.mark.parametrize(
    "bad_face_value",
    [
        Decimal("0"),
        Decimal("-100"),
        Decimal("NaN"),
        Decimal("Infinity"),
        Decimal("-Infinity"),
        1000.0,
        True,
    ],
)
def test_invalid_face_value_is_rejected(bad_face_value: object) -> None:
    """Zero, negative, non-Decimal, NaN, and Infinity face values are rejected."""
    kwargs = _valid_bond_kwargs()
    kwargs["face_value"] = bad_face_value
    with pytest.raises(BondValidationError):
        BondInstrument(**kwargs)


@pytest.mark.parametrize(
    "bad_coupon_rate",
    [
        Decimal("-0.01"),
        Decimal("NaN"),
        Decimal("Infinity"),
        Decimal("-Infinity"),
        0.05,
        False,
    ],
)
def test_invalid_coupon_rate_is_rejected(bad_coupon_rate: object) -> None:
    """Negative, non-Decimal, NaN, and Infinity coupon rates are rejected."""
    kwargs = _valid_bond_kwargs()
    kwargs["coupon_rate"] = bad_coupon_rate
    with pytest.raises(BondValidationError):
        BondInstrument(**kwargs)


@pytest.mark.parametrize("bad_currency", ["", "US", "USDD", "XYZ", "123"])
def test_invalid_currency_is_rejected(bad_currency: str) -> None:
    """Unsupported or malformed currencies are rejected."""
    kwargs = _valid_bond_kwargs()
    kwargs["currency"] = bad_currency
    with pytest.raises(BondValidationError, match="Unsupported currency"):
        BondInstrument(**kwargs)


@pytest.mark.parametrize("bad_isin", ["INVALID", "123456789012", "US123456789A"])
def test_invalid_isin_is_rejected(bad_isin: str) -> None:
    """Malformed ISINs are rejected."""
    kwargs = _valid_bond_kwargs()
    kwargs["isin"] = bad_isin
    with pytest.raises(BondValidationError, match="Invalid ISIN"):
        BondInstrument(**kwargs)


def test_invalid_frequency_is_rejected() -> None:
    """Arbitrary integers or unsupported frequencies are rejected."""
    kwargs = _valid_bond_kwargs()
    kwargs["coupon_frequency"] = 3
    with pytest.raises(BondValidationError, match="Unsupported coupon_frequency"):
        BondInstrument(**kwargs)


def test_issue_date_must_precede_maturity_date() -> None:
    """Issue date equal to or after maturity date is rejected."""
    kwargs = _valid_bond_kwargs()
    kwargs["issue_date"] = date(2029, 1, 15)
    with pytest.raises(BondValidationError, match="precede maturity_date"):
        BondInstrument(**kwargs)

    kwargs["issue_date"] = date(2030, 1, 15)
    with pytest.raises(BondValidationError, match="precede maturity_date"):
        BondInstrument(**kwargs)


def test_coupon_dates_outside_bond_range_are_rejected() -> None:
    """First/last coupon dates outside (issue_date, maturity_date) are rejected."""
    kwargs = _valid_bond_kwargs()
    kwargs["first_coupon_date"] = date(2024, 1, 15)
    with pytest.raises(BondValidationError, match="first_coupon_date"):
        BondInstrument(**kwargs)

    kwargs = _valid_bond_kwargs()
    kwargs["last_coupon_date"] = date(2029, 1, 15)
    with pytest.raises(BondValidationError, match="last_coupon_date"):
        BondInstrument(**kwargs)


def test_both_first_and_last_coupon_dates_rejected() -> None:
    """Simultaneous first and last coupon dates are rejected as unsupported double-stub."""
    kwargs = _valid_bond_kwargs()
    kwargs["first_coupon_date"] = date(2024, 4, 15)
    kwargs["last_coupon_date"] = date(2028, 10, 15)
    kwargs["schedule_generation_rule"] = ScheduleGenerationRule.BACKWARD
    with pytest.raises(BondValidationError, match="both first_coupon_date and last_coupon_date"):
        BondInstrument(**kwargs)
