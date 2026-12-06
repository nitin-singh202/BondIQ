"""Bounded deterministic caching and vectorized evaluation helpers."""

from collections.abc import Sequence
from functools import lru_cache

import numpy as np

from bondiq.cashflows import generate_cash_flows
from bondiq.domain import BondInstrument, CashFlow, CouponSchedule
from bondiq.schedule import generate_coupon_schedule

DEFAULT_CACHE_MAXSIZE = 4096
DEFAULT_MAX_BATCH_SIZE = 1000


@lru_cache(maxsize=DEFAULT_CACHE_MAXSIZE)
def get_cached_schedule(bond: BondInstrument) -> CouponSchedule:
    """Return a cached deterministic CouponSchedule for an immutable BondInstrument."""
    return generate_coupon_schedule(bond)


@lru_cache(maxsize=DEFAULT_CACHE_MAXSIZE)
def get_cached_cash_flows(bond: BondInstrument) -> tuple[CashFlow, ...]:
    """Return cached immutable cash flows for an immutable BondInstrument."""
    schedule = get_cached_schedule(bond)
    return tuple(generate_cash_flows(bond, schedule))


def get_cached_schedule_and_cash_flows(
    bond: BondInstrument,
) -> tuple[CouponSchedule, list[CashFlow]]:
    """Return cached schedule and a fresh shallow list copy of cash flows for M3 pricing."""
    schedule = get_cached_schedule(bond)
    cash_flows = get_cached_cash_flows(bond)
    return schedule, list(cash_flows)


def clear_analytics_caches() -> None:
    """Clear all bounded schedule and cash-flow caches."""
    get_cached_schedule.cache_clear()
    get_cached_cash_flows.cache_clear()


def get_analytics_cache_stats() -> dict[str, dict[str, int]]:
    """Return hit/miss/size statistics for bounded analytics caches."""
    sched_info = get_cached_schedule.cache_info()
    cf_info = get_cached_cash_flows.cache_info()
    return {
        "schedule_cache": {
            "hits": sched_info.hits,
            "misses": sched_info.misses,
            "maxsize": sched_info.maxsize or 0,
            "currsize": sched_info.currsize,
        },
        "cash_flow_cache": {
            "hits": cf_info.hits,
            "misses": cf_info.misses,
            "maxsize": cf_info.maxsize or 0,
            "currsize": cf_info.currsize,
        },
    }


def vectorized_dirty_prices(
    cash_flow_amounts: Sequence[float],
    cash_flow_times: Sequence[float],
    annual_yields: Sequence[float],
    payments_per_year: int,
) -> np.ndarray:
    """Evaluate unrounded dirty prices across multiple annual yields using NumPy.

    Follows M3 discounting convention:
    ``PV(y) = sum_i CF_i * (1 + y / m) ** (-periods_i)``,
    where ``cash_flow_times`` are compounding-period exponents ``periods_i = m * t_years``
    (matching ``DiscountedCashFlowTerm.periods_to_payment``).
    """
    if (
        isinstance(payments_per_year, bool)
        or not isinstance(payments_per_year, int)
        or payments_per_year <= 0
    ):
        raise ValueError("payments_per_year must be a positive integer")

    amounts = np.asarray(cash_flow_amounts, dtype=np.float64)
    times = np.asarray(cash_flow_times, dtype=np.float64)
    yields = np.asarray(annual_yields, dtype=np.float64)

    if yields.ndim != 1 or yields.size == 0:
        raise ValueError("annual_yields must be a non-empty 1D sequence")
    if amounts.shape != times.shape or amounts.ndim != 1 or amounts.size == 0:
        raise ValueError(
            "cash_flow_amounts and cash_flow_times must be non-empty 1D sequences of equal length"
        )
    if not (
        np.all(np.isfinite(amounts))
        and np.all(np.isfinite(times))
        and np.all(np.isfinite(yields))
    ):
        raise ValueError("cash_flow_amounts, cash_flow_times, and annual_yields must be finite")
    if np.any(times < 0.0):
        raise ValueError("cash_flow_times must be non-negative")

    bases = 1.0 + yields / float(payments_per_year)
    if np.any(bases <= 0.0):
        raise ValueError("1 + annual_yield / payments_per_year must be strictly positive")

    # Shape: (n_yields, n_cash_flows)
    discount_factors = np.power(bases[:, np.newaxis], -times[np.newaxis, :])
    result = discount_factors @ amounts
    if not np.all(np.isfinite(result)):
        raise ValueError("Vectorized pricing produced non-finite values (overflow/underflow)")
    return result
