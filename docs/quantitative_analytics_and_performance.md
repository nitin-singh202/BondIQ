# Quantitative Analytics, Scenario Analysis & Performance Engineering

## 1. Architecture & M3 Single Source of Truth

Milestone 6 extends BondIQ with stateless quantitative analytics and high-throughput batch pricing without altering any Milestone 1–5 financial formulas or database schemas:

- `src/bondiq/analytics/scenario_service.py`: Deterministic parallel yield-shift scenario analysis (`run_scenario_analysis`).
- `src/bondiq/analytics/sensitivity_service.py`: Configurable price-yield sensitivity grid (`compute_price_yield_sensitivity`).
- `src/bondiq/analytics/batch_service.py`: Deterministic batch pricing (`price_bond_batch`) with configurable batch limits (`DEFAULT_MAX_BATCH_SIZE = 1000`), ordered output, and per-item error isolation.
- `src/bondiq/analytics/performance.py`: Bounded `functools.lru_cache(maxsize=4096)` caching for immutable `BondInstrument` schedules and cash flows, plus `vectorized_dirty_prices` for NumPy discount-factor evaluation.

All scenario, sensitivity, and batch prices are computed through the Milestone 3 deterministic pricing engine (`price_bond` and `calculate_risk_metrics`), preserving exact day-count conventions, stub handling, and currency rounding.

## 2. Analytical Approximations vs. Exact Repricing

For each yield shift $\Delta y = \text{shift\_bps} / 10000$ around base yield $y_0$ with base dirty price $P_0$, modified duration $D_{\text{mod}}$, and convexity $C$:

- **Exact Dirty Price:** $P(y_0 + \Delta y)$ from M3 `price_bond`.
- **Duration-Only Approximation:** $\Delta P_{\text{dur}} = -D_{\text{mod}} \cdot P_0 \cdot \Delta y$.
- **Duration + Convexity Approximation:** $\Delta P_{\text{dur+conv}} = \left(-D_{\text{mod}} \cdot \Delta y + \frac{1}{2} C (\Delta y)^2\right) P_0$.

Both approximations and their exact errors against M3 repricing are reported separately in `ScenarioValuationItem` and `SensitivityPoint`.

## 3. Profiling & Optimization Findings

Profiling M3 on a 10-year semiannual `ACT/ACT_ICMA` bond showed that coupon schedule generation (`~0.055 ms`) and cash-flow generation (`~0.089 ms`) accounted for ~74% of cold `price_bond` latency (`~0.193 ms` cold vs `~0.044 ms` with precomputed schedule/cash flows).

Because `BondInstrument`, `CouponSchedule`, and `CashFlow` are frozen immutable dataclasses, bounded `lru_cache(maxsize=4096)` caching on `(bond,)` is safe and deterministic, and `get_cached_schedule_and_cash_flows` returns a shallow copy of the cash-flow list so callers cannot mutate cached state.

## 4. Reproducible Benchmark Results

Measured with `uv run python benchmarks/run_benchmarks.py` (with `tracemalloc` active):

- **Environment:** Python `3.12.12`, OS `Windows-11-10.0.26300-SP0`, CPU `Intel64 Family 6 Model 186 Stepping 2, GenuineIntel`, `numpy 2.4.6`, `scipy 1.15.2`.

| Mode | Batch Size (N) | p50 Latency (ms) | p95 Latency (ms) | Throughput (bonds/s) | Peak Traced Mem (KB) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Cold / Uncached | 1 | 1.212 | 1.861 | 825.0 | 22.8 |
| Cold / Uncached | 100 | 391.353 | 431.551 | 255.5 | 162.2 |
| Cold / Uncached | 1,000 | 4311.764 | 4587.394 | 231.9 | 1513.1 |
| Cold / Uncached | 10,000 | 45170.142 | 45170.142 | 221.4 | 7615.4 |
| Warm / Cached | 1 | 0.904 | 1.536 | 1106.1 | 10.7 |
| Warm / Cached | 100 | 92.039 | 132.425 | 1086.5 | 147.8 |
| Warm / Cached | 1,000 | 990.816 | 1157.674 | 1009.3 | 1503.3 |
| Warm / Cached | 10,000 | 10110.118 | 12117.721 | 989.1 | 15154.0 |

Additional measured operations:
- **Scenario analysis (9 shifts, cached):** `3.7465 ms/call`
- **Sensitivity profile (17 shifts, cached):** `5.1965 ms/call`
- **1,000 yield evaluations on 1 bond:** `879.669 ms` (M3 cold loop) vs `7.172 ms` (`vectorized_dirty_prices`, **122.7x faster**)
