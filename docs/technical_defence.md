# BondIQ Technical Defence

This document summarizes the engineering rationale, mathematical foundations, and empirical evidence behind BondIQ, grounded directly in the implemented codebase and test suite.

## 1. Problem Selection & Architecture
- **Why BondIQ:** Fixed-income valuation systems frequently suffer from opaque floating-point drift, inconsistent day-count handling on irregular stubs, and mutable market data that breaks historical auditability. BondIQ separates **contractual schedules** (M2), **deterministic pricing & risk** (M3), **versioned immutable market data** (M4), **market-aware valuation & replay** (M5), and **analytics/batch performance** (M6).
- **Single Source of Truth:** M4–M6 never reimplement pricing formulas; all valuations, scenarios, sensitivity grids, and batch items call `price_bond` and `calculate_risk_metrics` in `src/bondiq/pricing/`.

## 2. Deterministic Pricing, Day-Count Conventions & Schedules
- **Day-Count Conventions (M2):** Seven explicit conventions (`ACT/360`, `ACT/365_FIXED`, `ACT/ACT_ISDA`, `ACT/ACT_ICMA`, `30/360_US`, `30E/360`, `30E/360_ISDA`) implemented in `src/bondiq/conventions/` using `Decimal` arithmetic and verified with Hypothesis property tests and QuantLib reference tests.
- **Schedules & Stubs (M2):** `src/bondiq/schedule/generator.py` supports `FORWARD` and `BACKWARD` generation, `SHORT` and `LONG` stubs, and `end_of_month_rule` clamping without date drift. ICMA `ACT/ACT_ICMA` carries explicit `ReferencePeriod` context per coupon period.
- **Discounting & Accrued Interest (M3):** Cash flows are discounted from `settlement_date` using nominal annual yield compounded at coupon frequency $m$: $PV(y) = \sum_i CF_i (1 + y/m)^{-m t_i}$. Clean price is `dirty_price - accrued_interest`, rounded at the end using currency precision (`JPY=0`, `USD/EUR/GBP/INR/...=2`).
- **YTM Solver (M3):** `src/bondiq/pricing/yield_solver.py` uses `scipy.optimize.brentq` over the valid domain $y > -m$ with explicit convergence metadata (`converged`, `iterations`, `pricing_residual`).
- **Risk Metrics (M3):** Macaulay duration, Modified duration ($D_{\text{mac}} / (1 + y/m)$), Convexity, and DV01 (`1 bp` central finite difference using unrounded intermediate dirty prices) are cross-checked against QuantLib in `tests/integration/test_quantlib_pricing.py`.

## 3. Market Data, Interpolation & Historical Immutability
- **Provenance & Quality (M4):** Ingested observations carry source, timestamp, semantic type (`PAR_YIELD` / `ZERO_RATE`), and staleness classification. Stale/invalid observations are rejected from curve construction.
- **Interpolation (M4):** `src/bondiq/market_data/interpolation.py` implements linear interpolation for par yields and continuous zero rates, and log-discount-factor interpolation for discrete zero rates, with explicit boundary-clamping vs. strict extrapolation rejection.
- **Snapshot Immutability (M4 Hardening):** Snapshots pin exact curve and observation IDs via link tables. PostgreSQL migration `068499c9c43c` enforces 7 `BEFORE UPDATE OR DELETE` triggers so historical records cannot be modified even via direct SQL.
- **Market-Aware Valuation Limitations (M5):** Supports fixed-rate bullet bonds with additive credit spreads; does not perform full par-to-zero bootstrapping or Z-spread calibration, and flags par-yield approximations explicitly in valuation provenance.

## 4. Scenarios, Batch Pricing, Caching & Vectorization (M6)
- **Scenario & Sensitivity Analysis:** Parallel yield shifts (`1 bp = 0.0001`) compute exact M3 repriced dirty/clean prices alongside separately labeled duration-only and duration+convexity approximations.
- **Batch Pricing:** `price_bond_batch` preserves input ordering, isolates per-item errors, caps batch size at `1000` by default, and uses `BondRepository.get_by_ids` to avoid N+1 database queries.
- **Caching:** Profiling showed schedule + cash-flow generation accounted for ~74% of cold `price_bond` time. Bounded `lru_cache(maxsize=4096)` keyed by immutable frozen `BondInstrument` (all 16 fields) returns a fresh shallow `list` copy of cash flows, yielding ~4.0x–4.5x batch speedup (`1,009.3` vs `231.9` bonds/s at `N=1,000` solo).
- **NumPy Vectorization:** `vectorized_dirty_prices` evaluates `PV(y)` across yield vectors in `~1.7–7.2 ms` for `1,000` yields vs. `~266 ms` M3 precomputed and `~880–1,074 ms` M3 cold, matching unrounded M3 PV within `< 1e-10`. M3 remains authoritative for rounding and accrued interest.

## 5. Likely Evaluator Questions & Answers
1. **Why use `Decimal` in M2/M3 and `float64` in Brent/NumPy?**
   `Decimal` prevents binary representation drift in coupon amounts, day counts, and currency rounding; `brentq` and `vectorized_dirty_prices` use `float64` strictly for root-finding and vectorized discounting, with final prices rounded or validated against M3.
2. **How do you guarantee cached schedules never serve stale or mutated data?**
   `BondInstrument`, `CouponSchedule`, and `CashFlow` are `@dataclass(frozen=True, slots=True)`. Cache keys hash all 16 `BondInstrument` fields, and `get_cached_schedule_and_cash_flows` returns `list(cash_flows)` so caller mutations cannot touch the cached tuple.
3. **How is historical valuation replay protected from later market updates?**
   Snapshots pin immutable curve/observation rows via link tables, and 7 PostgreSQL triggers reject any `UPDATE` or `DELETE` on those historical tables.
4. **What are the main intentional scope boundaries?**
   Fixed-rate bullet bonds only (no callable/puttable/floating/amortizing bonds, no business-day calendars, no par-to-zero bootstrapping, no Z-spread solver, and synthetic sample market data in `data/`).
