"""Comprehensive Milestone 6 audit regression tests."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import date
from decimal import Decimal
from uuid import uuid4

import pytest

from bondiq.analytics import (
    BatchPricingItemRequest,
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
from bondiq.domain import (
    BondInstrument,
    CouponFrequency,
    DayCountConvention,
    ScheduleGenerationRule,
    StubPolicy,
)
from bondiq.pricing import price_bond
from bondiq.pricing.discounting import compute_future_cash_flow_times, discount_cash_flows


def _make_bond(
    *,
    frequency: CouponFrequency = CouponFrequency.SEMIANNUAL,
    convention: DayCountConvention = DayCountConvention.ACT_ACT_ICMA,
    coupon_rate: Decimal = Decimal("0.05"),
    face_value: Decimal = Decimal("1000"),
    currency: str = "USD",
    issue_date: date = date(2022, 1, 15),
    maturity_date: date = date(2027, 1, 15),
    first_coupon_date: date | None = None,
    last_coupon_date: date | None = None,
    eom: bool = False,
    schedule_rule: ScheduleGenerationRule = ScheduleGenerationRule.BACKWARD,
) -> BondInstrument:
    return BondInstrument(
        bond_id=uuid4(),
        name="Audit Bond",
        currency=currency,
        face_value=face_value,
        coupon_rate=coupon_rate,
        coupon_frequency=frequency,
        issue_date=issue_date,
        maturity_date=maturity_date,
        day_count_convention=convention,
        end_of_month_rule=eom,
        schedule_generation_rule=schedule_rule,
        first_coupon_date=first_coupon_date,
        last_coupon_date=last_coupon_date,
    )


@pytest.mark.parametrize(
    ("base_yield", "freq", "issue_d", "first_cpn"),
    [
        (Decimal("-0.015"), CouponFrequency.SEMIANNUAL, date(2022, 1, 15), None),
        (Decimal("0.0"), CouponFrequency.QUARTERLY, date(2022, 1, 15), None),
        (Decimal("0.06"), CouponFrequency.SEMIANNUAL, date(2022, 3, 15), date(2022, 7, 15)),
    ],
)
def test_scenario_analysis_across_yield_signs_frequencies_and_stubs(
    base_yield: Decimal,
    freq: CouponFrequency,
    issue_d: date,
    first_cpn: date | None,
) -> None:
    bond = _make_bond(frequency=freq, issue_date=issue_d, first_coupon_date=first_cpn)
    settle = date(2024, 5, 10)
    scenarios = [
        YieldShiftScenario("neg-large", Decimal("-150")),
        YieldShiftScenario("zero", Decimal("0")),
        YieldShiftScenario("pos-large", Decimal("500")),
    ]
    res = run_scenario_analysis(bond, settle, base_yield, scenarios=scenarios)
    assert res.scenarios[1].dirty_price == res.base_dirty_price
    assert res.scenarios[1].clean_price == res.base_clean_price
    assert res.scenarios[1].dirty_price_change == Decimal("0")
    assert (
        res.scenarios[0].dirty_price > res.scenarios[1].dirty_price > res.scenarios[2].dirty_price
    )

    for item in res.scenarios:
        m3 = price_bond(bond, settle, item.scenario_yield)
        assert item.dirty_price == m3.dirty_price
        assert item.clean_price == m3.clean_price


def test_sensitivity_201_point_limit_and_clean_dirty_identity() -> None:
    bond = _make_bond()
    settle = date(2024, 5, 10)
    ok_res = compute_price_yield_sensitivity(
        bond,
        settle,
        Decimal("0.05"),
        min_shift_bps=Decimal("-100"),
        max_shift_bps=Decimal("100"),
        step_bps=Decimal("1"),
    )
    assert len(ok_res.points) == 201
    for pt in ok_res.points:
        assert pt.clean_price == pt.dirty_price - pt.accrued_interest

    with pytest.raises(SensitivityValidationError, match="201"):
        compute_price_yield_sensitivity(
            bond,
            settle,
            Decimal("0.05"),
            min_shift_bps=Decimal("-101"),
            max_shift_bps=Decimal("100"),
            step_bps=Decimal("1"),
        )


@pytest.mark.parametrize(
    ("bond", "settle"),
    [
        (_make_bond(frequency=CouponFrequency.ANNUAL), date(2024, 3, 1)),
        (_make_bond(frequency=CouponFrequency.SEMIANNUAL), date(2024, 3, 1)),
        (_make_bond(frequency=CouponFrequency.QUARTERLY), date(2024, 3, 1)),
        (_make_bond(frequency=CouponFrequency.MONTHLY), date(2024, 3, 1)),
        (_make_bond(coupon_rate=Decimal("0")), date(2024, 3, 1)),
        (
            _make_bond(
                issue_date=date(2024, 2, 29),
                maturity_date=date(2028, 2, 29),
                eom=True,
            ),
            date(2024, 6, 15),
        ),
        (
            _make_bond(issue_date=date(2022, 3, 15), first_coupon_date=date(2022, 7, 15)),
            date(2024, 5, 10),
        ),
        (
            _make_bond(
                maturity_date=date(2026, 10, 15),
                last_coupon_date=date(2026, 7, 15),
                schedule_rule=ScheduleGenerationRule.FORWARD,
            ),
            date(2024, 5, 10),
        ),
        (_make_bond(face_value=Decimal("1000000"), currency="JPY"), date(2024, 3, 1)),
    ],
)
def test_vectorized_dirty_prices_matches_m3_across_conventions(
    bond: BondInstrument,
    settle: date,
) -> None:
    sched, cfs = get_cached_schedule_and_cash_flows(bond)
    m = bond.coupon_frequency.payments_per_year
    cf_times = compute_future_cash_flow_times(bond, sched, cfs, settle)
    amounts = [float(cf.unrounded_coupon_amount + cf.principal_amount) for cf, _ in cf_times]
    periods = [m * t_years for _, t_years in cf_times]

    yields = [Decimal("-0.02"), Decimal("0.0"), Decimal("0.06")]
    vec = vectorized_dirty_prices(amounts, periods, [float(y) for y in yields], m)

    for idx, yld in enumerate(yields):
        m3_unrounded = sum(
            term.present_value for term in discount_cash_flows(bond, sched, cfs, settle, yld)
        )
        assert abs(vec[idx] - m3_unrounded) < 1e-8 * max(1.0, float(bond.face_value))
        m3_rounded = price_bond(bond, settle, yld, schedule=sched, cash_flows=cfs)
        assert abs(vec[idx] - float(m3_rounded.dirty_price)) < (
            1.0 if bond.currency == "JPY" else 0.01
        )


@pytest.mark.parametrize(
    ("amounts", "times", "yields", "ppy"),
    [
        ([1000.0], [1.0], [float("nan")], 2),
        ([1000.0], [1.0], [float("inf")], 2),
        ([float("nan")], [1.0], [0.05], 2),
        ([1000.0], [float("inf")], [0.05], 2),
        ([1000.0], [-0.5], [0.05], 2),
        ([], [], [0.05], 2),
        ([1000.0], [1.0], [], 2),
        ([1000.0], [1.0], [0.05], 0),
        ([1000.0], [1.0], [0.05], -2),
        ([1000.0], [1.0], [-2.0], 2),
    ],
)
def test_vectorized_dirty_prices_rejects_invalid_inputs(
    amounts: list[float],
    times: list[float],
    yields: list[float],
    ppy: int,
) -> None:
    with pytest.raises(ValueError):
        vectorized_dirty_prices(amounts, times, yields, ppy)


def test_cache_key_completeness_mutation_isolation_and_concurrency() -> None:
    clear_analytics_caches()
    base = _make_bond()
    _, base_cfs = get_cached_schedule_and_cash_flows(base)

    # Mutating returned list must not affect cached tuple.
    base_cfs.clear()
    _, base_cfs_again = get_cached_schedule_and_cash_flows(base)
    assert len(base_cfs_again) == 10

    # Changing any bond term must produce a cache miss and distinct key.
    variants = [
        replace(base, issue_date=date(2022, 2, 15)),
        replace(base, maturity_date=date(2028, 1, 15)),
        replace(base, coupon_rate=Decimal("0.07")),
        replace(base, coupon_frequency=CouponFrequency.QUARTERLY),
        replace(base, day_count_convention=DayCountConvention.THIRTY_360_US),
        replace(base, first_coupon_date=date(2022, 7, 15), issue_date=date(2022, 3, 15)),
        replace(
            base,
            last_coupon_date=date(2026, 7, 15),
            maturity_date=date(2026, 10, 15),
            schedule_generation_rule=ScheduleGenerationRule.FORWARD,
        ),
        replace(base, end_of_month_rule=True),
        replace(base, face_value=Decimal("2000")),
        replace(base, currency="EUR"),
        replace(base, schedule_generation_rule=ScheduleGenerationRule.FORWARD),
        replace(base, stub_policy=StubPolicy.LONG),
    ]
    before_misses = get_analytics_cache_stats()["schedule_cache"]["misses"]
    for idx, variant in enumerate(variants, start=1):
        get_cached_schedule_and_cash_flows(variant)
        assert get_analytics_cache_stats()["schedule_cache"]["misses"] == before_misses + idx

    # Concurrent access across threads must return identical schedules/cash flows.
    def _fetch(_: int) -> int:
        _, cfs = get_cached_schedule_and_cash_flows(base)
        return len(cfs)

    with ThreadPoolExecutor(max_workers=8) as pool:
        counts = list(pool.map(_fetch, range(32)))
    assert counts == [10] * 32

    clear_analytics_caches()
    stats_after = get_analytics_cache_stats()
    assert stats_after["schedule_cache"]["currsize"] == 0
    assert stats_after["cash_flow_cache"]["currsize"] == 0


def test_batch_duplicate_bond_ids_and_mixed_conventions_match_m3() -> None:
    b1 = _make_bond(frequency=CouponFrequency.QUARTERLY, convention=DayCountConvention.ACT_360)
    b2 = _make_bond(frequency=CouponFrequency.ANNUAL, convention=DayCountConvention.THIRTY_360_US)
    settle = date(2024, 5, 10)
    reqs = [
        BatchPricingItemRequest("a", b1, settle, Decimal("0.04"), include_risk_metrics=True),
        BatchPricingItemRequest("b-bad", b2, date(2030, 1, 1), Decimal("0.05")),
        BatchPricingItemRequest("c-dup", b1, settle, Decimal("0.06"), include_risk_metrics=False),
    ]
    res = price_bond_batch(reqs)
    assert res.succeeded_count == 2
    assert res.failed_count == 1
    assert res.items[0].price == price_bond(b1, settle, Decimal("0.04"))
    assert res.items[2].price == price_bond(b1, settle, Decimal("0.06"))
