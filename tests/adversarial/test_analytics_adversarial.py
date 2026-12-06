"""Adversarial and boundary tests for Milestone 6 quantitative analytics."""

from datetime import date
from decimal import Decimal
from uuid import uuid4

import pytest

from bondiq.analytics import (
    BatchPricingItemRequest,
    ScenarioValidationError,
    UnsupportedAnalyticsInputError,
    YieldShiftScenario,
    compute_price_yield_sensitivity,
    price_bond_batch,
    run_scenario_analysis,
)
from bondiq.domain import BondInstrument, CouponFrequency, DayCountConvention


def _bond(*, coupon_rate: Decimal = Decimal("0.05")) -> BondInstrument:
    return BondInstrument(
        bond_id=uuid4(),
        name="Adversarial Bond",
        currency="USD",
        face_value=Decimal("1000"),
        coupon_rate=coupon_rate,
        coupon_frequency=CouponFrequency.SEMIANNUAL,
        issue_date=date(2022, 1, 15),
        maturity_date=date(2027, 1, 15),
        day_count_convention=DayCountConvention.ACT_ACT_ICMA,
    )


@pytest.mark.parametrize(
    "bad_yield",
    [Decimal("NaN"), Decimal("Infinity"), Decimal("-Infinity")],
)
def test_non_finite_yields_rejected(bad_yield: Decimal) -> None:
    bond = _bond()
    settle = date(2024, 6, 1)
    with pytest.raises(UnsupportedAnalyticsInputError):
        run_scenario_analysis(bond, settle, bad_yield)
    with pytest.raises(UnsupportedAnalyticsInputError):
        compute_price_yield_sensitivity(bond, settle, bad_yield)


def test_scenario_crossing_yield_domain_boundary_raises_validation_error() -> None:
    bond = _bond()  # semiannual => 1 + y/2 > 0 => y > -2.0
    settle = date(2024, 6, 1)
    extreme = [YieldShiftScenario("crash", Decimal("-25000"))]  # -250%
    with pytest.raises(ScenarioValidationError, match="invalid"):
        run_scenario_analysis(bond, settle, Decimal("0.05"), scenarios=extreme)


def test_zero_coupon_bond_scenario_and_sensitivity() -> None:
    zcb = _bond(coupon_rate=Decimal("0"))
    settle = date(2024, 6, 1)
    res = run_scenario_analysis(zcb, settle, Decimal("0.05"))
    assert res.base_accrued_interest == Decimal("0.00")
    assert len(res.scenarios) == 9
    # Higher convexity than short coupon bond; dur+conv approximation beats dur-only at +200bps.
    plus_200 = res.scenarios[-1]
    assert abs(plus_200.approximation_error_duration_convexity) < abs(
        plus_200.approximation_error_duration_only
    )


def test_batch_all_failing_items_isolated_cleanly() -> None:
    bond = _bond()
    requests = [
        BatchPricingItemRequest("bad-date", bond, date(2030, 1, 1), Decimal("0.05")),
        BatchPricingItemRequest("bad-nan", bond, date(2024, 6, 1), Decimal("NaN")),
        BatchPricingItemRequest("bad-domain", bond, date(2024, 6, 1), Decimal("-3.0")),
    ]
    res = price_bond_batch(requests)
    assert res.total_items == 3
    assert res.succeeded_count == 0
    assert res.failed_count == 3
    assert all(item.status == "error" for item in res.items)
