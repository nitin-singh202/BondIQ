"""Reproducible Milestone 6 benchmark script for BondIQ pricing and analytics.

Usage:
    uv run python benchmarks/run_benchmarks.py
"""

from __future__ import annotations

import platform
import statistics
import sys
import time
import tracemalloc
from datetime import date
from decimal import Decimal
from importlib.metadata import version
from uuid import UUID

from bondiq.analytics import (
    BatchPricingItemRequest,
    clear_analytics_caches,
    compute_price_yield_sensitivity,
    get_analytics_cache_stats,
    get_cached_schedule_and_cash_flows,
    price_bond_batch,
    run_scenario_analysis,
    vectorized_dirty_prices,
)
from bondiq.domain import BondInstrument, CouponFrequency, DayCountConvention
from bondiq.pricing import price_bond
from bondiq.pricing.discounting import compute_future_cash_flow_times, discount_cash_flows


def _build_portfolio(count: int, *, unique_bonds: bool = False) -> list[BatchPricingItemRequest]:
    base_bond = BondInstrument(
        bond_id=UUID("11111111-1111-1111-1111-111111111111"),
        name="10Y Benchmark",
        currency="USD",
        face_value=Decimal("1000"),
        coupon_rate=Decimal("0.06"),
        coupon_frequency=CouponFrequency.SEMIANNUAL,
        issue_date=date(2020, 1, 15),
        maturity_date=date(2030, 1, 15),
        day_count_convention=DayCountConvention.ACT_ACT_ICMA,
        first_coupon_date=date(2020, 7, 15),
    )
    items: list[BatchPricingItemRequest] = []
    settle = date(2025, 3, 10)
    for i in range(count):
        bond = (
            BondInstrument(
                bond_id=UUID(int=i + 1),
                name=f"Bond-{i}",
                currency="USD",
                face_value=Decimal("1000"),
                coupon_rate=Decimal("0.04") + Decimal(i % 40) * Decimal("0.001"),
                coupon_frequency=CouponFrequency.SEMIANNUAL,
                issue_date=date(2020, 1, 15),
                maturity_date=date(2030, 1, 15),
                day_count_convention=DayCountConvention.ACT_ACT_ICMA,
                first_coupon_date=date(2020, 7, 15),
            )
            if unique_bonds
            else base_bond
        )
        yld = Decimal("0.03") + Decimal(i % 50) * Decimal("0.001")
        items.append(
            BatchPricingItemRequest(
                item_id=f"item-{i}",
                bond=bond,
                settlement_date=settle,
                annual_yield=yld,
                include_risk_metrics=False,
            )
        )
    return items


def _percentile(sorted_vals: list[float], pct: float) -> float:
    if not sorted_vals:
        return 0.0
    idx = min(len(sorted_vals) - 1, max(0, int(round((pct / 100.0) * (len(sorted_vals) - 1)))))
    return sorted_vals[idx]


def _measure_batch(
    size: int,
    *,
    use_cache: bool,
    unique_bonds: bool,
    repeats: int,
) -> dict[str, float]:
    items = _build_portfolio(size, unique_bonds=unique_bonds)
    latencies_ms: list[float] = []
    tracemalloc.start()
    for _ in range(repeats):
        if not use_cache:
            clear_analytics_caches()
        t0 = time.perf_counter()
        res = price_bond_batch(items, max_batch_size=max(10000, size), use_cache=use_cache)
        dt_ms = (time.perf_counter() - t0) * 1000.0
        assert res.succeeded_count == size
        latencies_ms.append(dt_ms)
    _, peak_bytes = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    latencies_ms.sort()
    median_ms = statistics.median(latencies_ms)
    throughput = (size / (median_ms / 1000.0)) if median_ms > 0 else 0.0
    return {
        "size": float(size),
        "p50_ms": median_ms,
        "p95_ms": _percentile(latencies_ms, 95.0),
        "p99_ms": _percentile(latencies_ms, 99.0),
        "throughput_bps": throughput,
        "peak_kb": peak_bytes / 1024.0,
    }


def main() -> None:
    print("=== BondIQ Milestone 6 Reproducible Benchmark ===")
    print(f"Python: {sys.version.split()[0]} | OS: {platform.platform()}")
    print(f"CPU: {platform.processor()} | numpy: {version('numpy')} | scipy: {version('scipy')}")
    print()

    # 1. Cold vs Warm single-bond batch sizes
    for mode_label, use_cache, unique in [
        ("Cold / Uncached (unique bonds, no cache)", False, True),
        ("Warm / Cached (repeated benchmark bond)", True, False),
    ]:
        print(f"--- {mode_label} ---")
        for size, repeats in [(1, 100), (100, 20), (1000, 5), (10000, 2)]:
            if size == 10000 and not use_cache:
                repeats = 1
            clear_analytics_caches()
            if use_cache:
                # Warm cache once before timed repeats
                warm_items = _build_portfolio(1, unique_bonds=False)
                price_bond_batch(warm_items, use_cache=True)
            stats = _measure_batch(size, use_cache=use_cache, unique_bonds=unique, repeats=repeats)
            print(
                f"  N={int(stats['size']):>5d} | "
                f"p50={stats['p50_ms']:>8.3f} ms | "
                f"p95={stats['p95_ms']:>8.3f} ms | "
                f"p99={stats['p99_ms']:>8.3f} ms | "
                f"throughput={stats['throughput_bps']:>9.1f} bonds/s | "
                f"peak_mem={stats['peak_kb']:>7.1f} KB"
            )
        print()

    # 2. Scenario & Sensitivity latency
    bond = _build_portfolio(1)[0].bond
    settle = date(2025, 3, 10)
    clear_analytics_caches()
    t0 = time.perf_counter()
    for _ in range(100):
        run_scenario_analysis(bond, settle, Decimal("0.055"))
    scen_ms = (time.perf_counter() - t0) / 100 * 1000.0

    t0 = time.perf_counter()
    for _ in range(100):
        compute_price_yield_sensitivity(bond, settle, Decimal("0.055"))
    sens_ms = (time.perf_counter() - t0) / 100 * 1000.0
    print(f"Scenario analysis (9 shifts, cached):   {scen_ms:.4f} ms/call")
    print(f"Sensitivity profile (17 shifts, cached): {sens_ms:.4f} ms/call")
    print(f"Cache stats: {get_analytics_cache_stats()}")

    # 3. Vectorized NumPy vs pure M3 loop for 1,000 yield evaluations on 1 bond
    yields_dec = [Decimal("0.01") + Decimal(i) * Decimal("0.0001") for i in range(1000)]
    yields_flt = [float(y) for y in yields_dec]
    sched, cfs = get_cached_schedule_and_cash_flows(bond)
    m = bond.coupon_frequency.payments_per_year
    cf_times = compute_future_cash_flow_times(bond, sched, cfs, settle)
    cf_amounts = [float(cf.unrounded_coupon_amount + cf.principal_amount) for cf, _ in cf_times]
    cf_periods = [m * t_years for _, t_years in cf_times]

    t0 = time.perf_counter()
    for y in yields_dec:
        price_bond(bond, settle, y)
    m3_cold_1k_ms = (time.perf_counter() - t0) * 1000.0

    t0 = time.perf_counter()
    for y in yields_dec:
        price_bond(bond, settle, y, schedule=sched, cash_flows=cfs)
    m3_precomp_1k_ms = (time.perf_counter() - t0) * 1000.0

    t0 = time.perf_counter()
    vec_prices = vectorized_dirty_prices(cf_amounts, cf_periods, yields_flt, m)
    vec_1k_ms = (time.perf_counter() - t0) * 1000.0

    # Verify exact numerical equivalence between NumPy vectorized and M3 unrounded PV
    for idx in (0, 500, 999):
        m3_pv = sum(
            term.present_value
            for term in discount_cash_flows(bond, sched, cfs, settle, yields_dec[idx])
        )
        assert abs(vec_prices[idx] - m3_pv) < 1e-10

    print(f"1,000 yields on 1 bond (M3 cold loop):       {m3_cold_1k_ms:.3f} ms")
    print(f"1,000 yields on 1 bond (M3 precomputed):     {m3_precomp_1k_ms:.3f} ms")
    print(f"1,000 yields on 1 bond (NumPy vec, exact):   {vec_1k_ms:.3f} ms")


if __name__ == "__main__":
    main()
