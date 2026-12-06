"""Unit tests for Milestone 6 scenario analysis, sensitivity, batch pricing, and caching."""

from datetime import date
from decimal import Decimal
from uuid import uuid4

import pytest

from bondiq.analytics import (
    BatchPricingError,
    BatchPricingItemRequest,
    ScenarioValidationError,
    SensitivityValidationError,
    YieldShiftScenario,
    clear_analytics_caches,
    compute_price_yield_sensitivity,
    get_analytics_cache_stats,
    get_cached_schedule_and_cash_flows,
    price_bond_batch,
    run_scenario_analysis,
    vectorized_dirty_prices,
)
from bondiq.domain import BondInstrument, CouponFrequency, DayCountConvention
from bondiq.pricing import calculate_risk_metrics, price_bond
from bondiq.pricing.discounting import compute_future_cash_flow_times, discount_cash_flows


def _sample_bond() -> BondInstrument:
    return BondInstrument(
        bond_id=uuid4(),
        name="10Y Benchmark Bond",
        currency="USD",
        face_value=Decimal("1000"),
        coupon_rate=Decimal("0.06"),
        coupon_frequency=CouponFrequency.SEMIANNUAL,
        issue_date=date(2020, 1, 15),
        maturity_date=date(2030, 1, 15),
        day_count_convention=DayCountConvention.ACT_ACT_ICMA,
        first_coupon_date=date(2020, 7, 15),
    )


def test_scenario_analysis_m3_parity_and_convexity_approximation() -> None:
    clear_analytics_caches()
    bond = _sample_bond()
    settle = date(2025, 3, 10)
    base_yield = Decimal("0.055")

    result = run_scenario_analysis(bond, settle, base_yield)
    assert len(result.scenarios) == 9
    assert result.base_dirty_price == price_bond(bond, settle, base_yield).dirty_price

    for item in result.scenarios:
        m3_price = price_bond(bond, settle, item.scenario_yield)
        assert item.dirty_price == m3_price.dirty_price
        assert item.clean_price == m3_price.clean_price
        assert item.accrued_interest == m3_price.accrued_interest

        if item.shift_bps == 0:
            assert item.dirty_price_change == Decimal("0")
            assert item.clean_price_change == Decimal("0")
        elif abs(item.shift_bps) >= Decimal("100"):
            # Duration + convexity must be closer to actual dirty price change than duration alone.
            assert abs(item.approximation_error_duration_convexity) < abs(
                item.approximation_error_duration_only
            )

    # Monotonic inverse relationship: higher yield => lower dirty price.
    prices = [item.dirty_price for item in result.scenarios]
    assert prices == sorted(prices, reverse=True)


def test_scenario_validation_rejects_duplicates_and_empty_list() -> None:
    bond = _sample_bond()
    settle = date(2025, 3, 10)

    with pytest.raises(ScenarioValidationError, match="must not be empty"):
        run_scenario_analysis(bond, settle, Decimal("0.05"), scenarios=[])

    dup = [
        YieldShiftScenario("s1", Decimal("25")),
        YieldShiftScenario("s1", Decimal("50")),
    ]
    with pytest.raises(ScenarioValidationError, match="Duplicate scenario_id"):
        run_scenario_analysis(bond, settle, Decimal("0.05"), scenarios=dup)


def test_sensitivity_profile_grid_and_m3_parity() -> None:
    bond = _sample_bond()
    settle = date(2025, 3, 10)
    base_yield = Decimal("0.05")

    profile = compute_price_yield_sensitivity(bond, settle, base_yield)
    assert len(profile.points) == 17  # -200 to +200 step 25
    assert profile.points[0].shift_bps == Decimal("-200")
    assert profile.points[-1].shift_bps == Decimal("200")

    for pt in profile.points:
        m3_price = price_bond(bond, settle, pt.yield_value)
        assert pt.dirty_price == m3_price.dirty_price
        assert pt.clean_price == m3_price.clean_price

    custom = compute_price_yield_sensitivity(
        bond,
        settle,
        base_yield,
        shift_bps_list=[Decimal("-50"), Decimal("0"), Decimal("50")],
    )
    assert [p.shift_bps for p in custom.points] == [Decimal("-50"), Decimal("0"), Decimal("50")]

    with pytest.raises(SensitivityValidationError):
        compute_price_yield_sensitivity(bond, settle, base_yield, step_bps=Decimal("0"))

    with pytest.raises(SensitivityValidationError):
        compute_price_yield_sensitivity(
            bond,
            settle,
            base_yield,
            min_shift_bps=Decimal("100"),
            max_shift_bps=Decimal("-100"),
        )


def test_batch_pricing_ordering_isolation_and_cache_equivalence() -> None:
    clear_analytics_caches()
    bond1 = _sample_bond()
    bond2 = _sample_bond()
    settle = date(2025, 3, 10)

    requests = [
        BatchPricingItemRequest(
            "item-0", bond1, settle, Decimal("0.05"), include_risk_metrics=True
        ),
        BatchPricingItemRequest("item-bad", bond2, date(2035, 1, 1), Decimal("0.05")),
        BatchPricingItemRequest(
            "item-2", bond1, settle, Decimal("0.06"), include_risk_metrics=False
        ),
    ]

    cached_res = price_bond_batch(requests, use_cache=True)
    uncached_res = price_bond_batch(requests, use_cache=False)

    assert cached_res.total_items == 3
    assert cached_res.succeeded_count == 2
    assert cached_res.failed_count == 1
    assert [i.index for i in cached_res.items] == [0, 1, 2]
    assert [i.item_id for i in cached_res.items] == ["item-0", "item-bad", "item-2"]

    assert cached_res.items[0].status == "success"
    assert cached_res.items[0].price == price_bond(bond1, settle, Decimal("0.05"))
    assert cached_res.items[0].risk == calculate_risk_metrics(bond1, settle, Decimal("0.05"))

    assert cached_res.items[1].status == "error"
    assert cached_res.items[1].price is None
    assert cached_res.items[1].error_code is not None

    assert cached_res.items[2].status == "success"
    assert cached_res.items[2].price == uncached_res.items[2].price

    with pytest.raises(BatchPricingError):
        price_bond_batch([])
    with pytest.raises(BatchPricingError):
        price_bond_batch(requests, max_batch_size=2)


def test_analytics_cache_stats_and_vectorized_parity() -> None:
    clear_analytics_caches()
    bond = _sample_bond()
    settle = date(2025, 3, 10)

    sched1, cfs1 = get_cached_schedule_and_cash_flows(bond)
    sched2, cfs2 = get_cached_schedule_and_cash_flows(bond)
    assert sched1 == sched2
    assert cfs1 == cfs2
    assert cfs1 is not cfs2  # fresh list copy prevents caller mutation of cached tuple

    stats = get_analytics_cache_stats()
    assert stats["schedule_cache"]["hits"] >= 1
    assert stats["cash_flow_cache"]["hits"] >= 1

    m = bond.coupon_frequency.payments_per_year
    cf_times = compute_future_cash_flow_times(bond, sched1, cfs1, settle)
    amounts = [float(cf.unrounded_coupon_amount + cf.principal_amount) for cf, _ in cf_times]
    periods = [m * t_years for _, t_years in cf_times]

    test_yields = [Decimal("-0.01"), Decimal("0.0"), Decimal("0.055"), Decimal("0.12")]
    vec = vectorized_dirty_prices(
        amounts,
        periods,
        [float(y) for y in test_yields],
        m,
    )
    for idx, yld in enumerate(test_yields):
        terms = discount_cash_flows(bond, sched1, cfs1, settle, yld)
        exact_unrounded = sum(term.present_value for term in terms)
        assert abs(vec[idx] - exact_unrounded) < 1e-10
