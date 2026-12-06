# BondIQ Evaluator Demonstration Script

This reproducible walkthrough demonstrates BondIQ end-to-end across its PostgreSQL persistence layer, deterministic M2/M3 pricing engine, M4/M5 market-data & snapshot replay layer, M6 scenario/batch analytics, and M8 React frontend.

## Prerequisites
1. Start PostgreSQL + FastAPI backend:
   ```bash
   docker compose up -d
   curl http://127.0.0.1:8001/health/ready
   # Expected: {"status":"ready","database":"connected"}
   ```
2. Start the React frontend:
   ```bash
   cd frontend
   npm run dev -- --host 127.0.0.1 --port 5173
   ```
3. Open `http://127.0.0.1:5173/` in a browser.

---

## 13-Step End-to-End Walkthrough

1. **Open Executive Overview (`/`):**
   - Confirm the top-right status pill displays **`API + PostgreSQL Ready`**.
   - Observe live PostgreSQL counts for **Stored Yield Curves**, **Market Observations**, and **Credit Spreads**, plus the interactive **Reference Yield Curve** chart (labeled `SYNTHETIC DATASET` when backed by `data/us_treasury_synthetic_sample.json`).
2. **Create or Select a Bond (`/pricing`):**
   - Click **Bond Pricing** in the sidebar.
   - Click **New Bond**, keep or customize the 5Y benchmark terms (`USD`, `1000.00`, `0.055`, `SEMIANNUAL`, `ACT/ACT_ICMA`, `2022-01-15` → `2027-01-15`), and click **Create Bond**.
   - Expected: Toast confirmation and active bond summary bar with persisted PostgreSQL UUID.
3. **Price the Bond from Yield:**
   - Ensure mode is **Price from Yield**, settlement date `2024-06-10`, annual yield `0.055`.
   - Click **Calculate Bond Price**.
   - Expected: Backend returns Clean Price (`$999.94`), Dirty Price (`$1,022.15`), Accrued Interest (`$22.21`), and `6` future cashflows.
4. **Solve YTM from Price:**
   - Switch toggle to **Solve YTM**, enter Clean Price `999.94`, and click **Solve Yield to Maturity**.
   - Expected: Brent solver converges cleanly (`converged=true`) back to `~5.5000%` with iteration count and pricing residual.
5. **Inspect Cashflow & Coupon Schedule:**
   - Review the **Cashflows (10)** table (`2022-07-15` through `2027-01-15`, showing `COUPON` and final `COUPON_AND_PRINCIPAL` `$1,027.50`), then switch to **Schedule (10)** to inspect accrual boundaries and ICMA reference periods.
6. **Open Risk Analytics (`/risk`):**
   - Click **Analyze Risk →** in the page header.
   - Expected: Bond ID, settlement date, and yield carry over automatically into **Risk & Scenario Laboratory**.
7. **Run Risk & Scenario Analysis:**
   - Click **Run Analysis**.
   - Expected: M3 metrics render (**Macaulay Duration** `2.4024 yrs`, **Modified Duration** `2.3381`, **Convexity** `6.9094`, **DV01** `$0.24`), Recharts plots **Exact Dirty Price (M3)** vs. **Duration-Only** and **Duration + Convexity** approximations, and the 9-row scenario table displays exact repricing alongside Taylor approximation errors.
8. **Select a Market Curve (`/market`):**
   - Click **Market Intelligence** in the sidebar.
   - Select a stored reference curve on the **Yield Curves** tab, inspect its `PAR_YIELD` / `ZERO_RATE` semantics and node table, and test the **Tenor Interpolation Tool** (e.g., `3.5` years).
9. **Pin a Market Snapshot:**
   - Click **Pin Curve to Immutable Snapshot**.
   - Expected: Creates an immutable snapshot in PostgreSQL (`068499c9c43c` triggers protect all pinned rows) and populates the Snapshot UUID.
10. **Perform Market-Aware Valuation:**
    - Switch to **Market Valuation, Replay & Compare** tab and click **Value Bond**.
    - Expected: Displays resolved market yield, M3 clean/dirty prices, risk metrics, provenance (`curve_name`, `curve_version`, `snapshot_id`), explicit `INDICATIVE_PAR_YIELD_PROXY` classification, and proxy warnings.
11. **Replay Against Historical Snapshot:**
    - Click **Replay** (or navigate to **Valuation History** `/history` and click **Replay** on the logged entry).
    - Expected: Reproduces the exact same valuation from the pinned immutable snapshot (`Historical snapshot replayed` toast).
12. **Run Batch Valuation (`/batch`):**
    - Click **Batch Valuation** in the sidebar, click **Add Row**, paste an invalid UUID (`22222222-2222-2222-2222-222222222222`) on row 2 while keeping your valid bond on row 1, and click **Run Batch**.
    - Expected: `1/2` succeeded (`SUCCESS` with M3 prices/risk) and `1/2` failed (`BondNotFound` isolated cleanly). Test **Errors Only** filter and **Export CSV**.
13. **Explain Provenance & Limitations:**
    - Note that all deterministic prices/risk metrics originate from the Python M3 engine, synthetic sample market data is explicitly tagged `SYNTHETIC_DATASET`, and par-yield curves without bootstrapping are flagged `INDICATIVE_PAR_YIELD_PROXY`.
