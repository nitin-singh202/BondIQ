# AI Assistance Audit

This document records AI tools used during the development of **BondIQ**, what they assisted with, human verification performed, and any observed issues, incorrect assumptions, or fixes.

## Milestone 1 — Backend Foundation & PostgreSQL Infrastructure

### Tools Used
- **Antigravity AI Coding Assistant**: Assisted with scaffolding the Milestone 1 repository structure, FastAPI application factory, Pydantic Settings configuration, SQLAlchemy 2.x engine/session lifecycle, Alembic setup, Docker/Docker Compose configuration, pytest unit/integration tests, and documentation.

### Observed Issues / Incorrect Assumptions
- No flawed AI-generated domain logic was encountered in Milestone 1.

---

## Milestone 2 — Financial Domain Models, Day-Count Engine & Cash-Flow Schedule Generator

### Tools Used
- **Antigravity AI Coding Assistant**: Assisted with implementing the `BondInstrument` domain model, 7 day-count conventions (`ACT/360`, `ACT/365_FIXED`, `ACT/ACT_ISDA`, `ACT/ACT_ICMA`, `30/360_US`, `30E/360`, `30E/360_ISDA`), forward/backward schedule generator with stub & EOM rules, deterministic cash-flow generator, PostgreSQL persistence + Alembic migration, Bond API endpoints, Hypothesis property tests, adversarial tests, and QuantLib reference comparison tests.

### Observed Issues, Diagnosis, and Fixes
1. **Property test assumption on `ACT/ACT_ICMA` zero-length intervals (`tests/property/test_day_count_properties.py`):**
   - **What happened:** The initial Hypothesis property test `test_identical_dates_always_zero` called `year_fraction(d, d, convention)` without passing `reference_period` for `ACT/ACT_ICMA`, causing `MissingReferencePeriodError`.
   - **Diagnosis:** `year_fraction_act_act_icma` intentionally validates that `reference_periods` are present *before* short-circuiting `start_date == end_date`, so missing ICMA context is never silently ignored.
   - **Fix & verification:** Updated `test_identical_dates_always_zero` to supply a valid `ReferencePeriod` (and `maturity_date=d` for `30E/360_ISDA`) while preserving the strict `MissingReferencePeriodError` guard in `src/bondiq/conventions/actual_actual.py`. Verified by re-running `uv run pytest` (all 105 tests passing).

### Verification Performed
- Independent reference comparison against `QuantLib==1.44` for `ACT/360`, `ACT/365_FIXED`, `ACT/ACT_ISDA`, `ACT/ACT_ICMA`, `30/360_US`, `30E/360`, and regular semiannual schedules.
- Live PostgreSQL 16.8 persistence, Alembic migration (`798e82ef679e`), and FastAPI endpoint smoke tests.

---

## Milestone 3 — Deterministic Bond Pricing & Risk Analytics Engine

### Tools Used
- **Antigravity AI Coding Assistant**: Assisted with implementing accrued interest, clean/dirty discounting, `scipy.optimize.brentq` YTM solver, Macaulay/Modified duration, analytical convexity, central-difference DV01, `/api/v1/pricing/*` endpoints, and QuantLib/Hypothesis/adversarial test suites.

### Observed Issues, Diagnosis, and Fixes
1. **Intermediate coupon rounding in discounting and YTM solver (`src/bondiq/pricing/discounting.py`, `src/bondiq/pricing/yield_solver.py`):**
   - **What happened:** Initial QuantLib comparison on `MONTHLY + ACT/365_FIXED` and `Short First + ACT/ACT_ICMA` bonds showed a ~0.004–0.007 price difference on 100 face and a ~7.6e-5 YTM difference.
   - **Diagnosis:** `discount_cash_flows` and `solve_ytm` used `cf.total_amount` (which includes currency-rounded `coupon_amount`) instead of `cf.unrounded_coupon_amount + cf.principal_amount`, introducing premature intermediate rounding before discounting.
   - **Fix & verification:** Updated both `discount_cash_flows` and `solve_ytm` to discount `cf.unrounded_coupon_amount + cf.principal_amount`, reserving `ROUND_HALF_UP` quantization strictly for final reported monetary outputs. Re-running `tests/integration/test_quantlib_pricing.py` passed all 7 QuantLib reference suites.

---

## Milestone 4 — Market Data & Yield Curve Infrastructure

### Tools Used
- **Antigravity AI Coding Assistant**: Assisted with market data domain models, unit normalization, curve construction, interpolation, credit spreads, bond-to-curve mapping, historical snapshots, PostgreSQL ORM/Alembic migration (`36c7d0298ff7`), API routes, committed synthetic sample fixture, and tests.

### Observed Issues, Diagnosis, and Fixes
1. **Python 3.12 `(str, Enum)` stringification in ingestion (`src/bondiq/market_data/ingestion.py`):**
   - **What happened:** Integration test `test_end_to_end_market_data_curve_snapshot_and_pricing_workflow` raised `ValueError: 'TenorUnit.MONTHS' is not a valid TenorUnit`.
   - **Diagnosis:** FastAPI/Pydantic deserialized `tenor_unit` into a `TenorUnit` enum instance before `model_dump()`, and `str(TenorUnit.MONTHS)` in Python 3.12 yields `'TenorUnit.MONTHS'` rather than `'MONTHS'`.
   - **Fix & verification:** Updated `prepare_observations_for_ingestion` to check `isinstance(..., TenorUnit)` / `isinstance(..., ValueUnit)` before falling back to enum lookup. Verified by re-running `uv run pytest -q` (161 passed).

---

## Milestone 5 — Market-Aware Bond Valuation & Analytics

### Tools Used
- **Antigravity AI Coding Assistant**: Assisted with `src/bondiq/market_valuation/` domain/resolver/valuation/comparison/replay services, `/api/v1/market-valuation/*` API endpoints, `docs/market_aware_valuation_methodology.md`, and unit/integration replay tests.

### Observed Issues / Verification
- No flawed AI-generated logic was observed in Milestone 5; all new orchestration cleanly reuses Milestone 3 (`calculate_bond_analytics`) and Milestone 4 (`resolve_market_reference_yield`) without duplicating financial formulas.

## Milestone 6: Quantitative Analytics, Scenario Analysis & Performance Engineering
- **Audit Scope:** `src/bondiq/analytics/` (`scenario_service.py`, `sensitivity_service.py`, `batch_service.py`, `performance.py`, `domain.py`, `exceptions.py`), `src/bondiq/api/analytics.py`, `src/bondiq/api/pricing.py` (`/batch`), `src/bondiq/schemas/analytics.py`, and `benchmarks/run_benchmarks.py`.
- **Verification:**
  - Confirmed M3 `price_bond` and `calculate_risk_metrics` remain the single source of truth for all scenario, sensitivity, and batch outputs.
  - Confirmed bounded `lru_cache(maxsize=4096)` caches only immutable `BondInstrument` schedules/cash flows and returns shallow list copies so callers cannot mutate cached state.
  - Confirmed `vectorized_dirty_prices` matches unrounded M3 `discount_cash_flows` within `< 1e-10` in unit tests.
  - Confirmed all benchmark numbers in `docs/quantitative_analytics_and_performance.md` were directly measured via `uv run python benchmarks/run_benchmarks.py`.
