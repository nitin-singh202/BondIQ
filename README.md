# BondIQ — High-Precision Bond Pricing Engine

> Submission for the **Yubi Engineering Challenge – Problem 1: High-Precision Bond Pricing Engine**

[![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.135-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 19](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-5.x-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16%20%2F%20Neon-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![QuantLib](https://img.shields.io/badge/QuantLib-1.44%20Verified-1F2937)](https://www.quantlib.org/)
[![Docker](https://img.shields.io/badge/Docker-Ready-2496ED?logo=docker&logoColor=white)](https://www.docker.com/)

**[Live Application](https://bondiq.vercel.app)** · **[Demo Video](https://youtu.be/JV-lT44vowU)** · **[Backend API](https://bondiq-59fy.onrender.com)** · **[GitHub Repository](https://github.com/nitin-singh202/BondIQ)**

![BondIQ Executive Overview](Photos/image.png)
*BondIQ Executive Overview showing live backend readiness, stored yield curves, synthetic market-data disclosures, and session valuation activity.*

---

## Overview

**BondIQ** is a full-stack fixed-income pricing, risk analytics, and market intelligence platform for fixed-rate bullet bonds. Fixed-income valuation demands exact convention handling—across day-count fractions, stub schedules, and accrued interest—where small rounding or date-arithmetic discrepancies compound into material pricing errors. BondIQ solves this with a deterministic, `Decimal`-driven pricing core cross-validated against `QuantLib 1.44`, paired with a safeguarded `brentq` yield-to-maturity solver and analytical risk metrics. Immutable market-data snapshots, yield curves, and credit spreads complement the core pricer to enable market-aware valuation, historical replay, and high-throughput batch analytics.

---

## Key Capabilities

- **Deterministic Bond Pricing:** Convention-aware accrued interest, clean price, dirty price, and cash-flow schedules across `ANNUAL`, `SEMIANNUAL`, `QUARTERLY`, and `MONTHLY` frequencies.
- **Day-Count & Schedule Engine:** Supports 7 conventions (`ACT/360`, `ACT/365_FIXED`, `ACT/ACT_ISDA`, `ACT/ACT_ICMA`, `30/360_US`, `30E/360`, `30E/360_ISDA`) with `FORWARD`/`BACKWARD` schedule generation, `SHORT`/`LONG` stubs, and EOM rules.
- **Safeguarded YTM Solver:** Root-finding via `scipy.optimize.brentq` with explicit bracketing and convergence diagnostics.
- **Risk & Scenario Analytics:** Macaulay duration, modified duration, analytical convexity, central-difference DV01, parallel yield-shift scenarios (`-200 bps` to `+200 bps`), and price-yield sensitivity grids comparing exact vs. Taylor approximations.
- **Market Intelligence & Curves:** Provenance-tracked observations, quality evaluation (`VALID`, `SUSPECT`, `INVALID`, `STALE`), `PAR_YIELD` / `ZERO_RATE` curves, linear and continuous-zero interpolation, and credit spreads (`Z_SPREAD`, `I_SPREAD`, `G_SPREAD`).
- **Market-Aware Valuation & Replay:** Resolves reference yields from immutable PostgreSQL snapshots, compares theoretical vs. observed prices, and replays historical valuations reproducibly.
- **Batch Valuation & Performance:** Ordered batch pricing (up to `1000` items per request) with per-item error isolation, bounded `lru_cache(maxsize=4096)` schedule caching, and NumPy vectorized dirty-price evaluation.

---

## Architecture

```mermaid
flowchart LR
    UI["React + Vite Frontend (Vercel)"] -->|HTTPS JSON + CORS| API["FastAPI Backend (Render / Docker)"]
    API --> Domain["Domain & Schedule Engine (Decimal, 7 Day-Counts)"]
    API --> Pricing["Deterministic Pricer & Risk (SciPy brentq, Duration, DV01)"]
    API --> Analytics["Batch & Scenario Engine (LRU Cache, NumPy)"]
    API --> Market["Market Data & Valuation Resolver (Curves, Spreads, Replay)"]
    Domain --> DB["PostgreSQL / Neon (SQLAlchemy 2 + Alembic + Immutability Triggers)"]
    Market --> DB
```

BondIQ strictly separates **deterministic financial calculations** (`domain`, `conventions`, `schedule`, `cashflows`, `pricing`) from **market data inputs** (`market_data`, `market_valuation`). Core pricing depends only on contractual instrument terms, settlement date, and yield, while market-aware workflows resolve yields from versioned curves and immutable snapshots before delegating to the same authoritative pricing core.

---

## Technology Stack

| Layer | Technologies |
|---|---|
| **Backend** | Python 3.12, FastAPI, Uvicorn, Pydantic 2.x, Pydantic Settings |
| **Frontend** | React 19, TypeScript, Vite, Tailwind CSS v4, Recharts, TanStack Query, Zod |
| **Database** | PostgreSQL (16.8 local / Neon Serverless in production), SQLAlchemy 2.x, psycopg 3, Alembic |
| **Financial Computation** | Python `Decimal`, SciPy (`brentq`), NumPy, QuantLib 1.44 (reference validation) |
| **Testing & Quality** | pytest, Hypothesis, HTTPX, Vitest, Testing Library, Ruff, oxlint |
| **Deployment & Infra** | Docker, Docker Compose, `uv` (`uv.lock`), Render (API), Vercel (Frontend), Neon (DB) |

---

## Engineering & Correctness

- **Decimal Financial Precision:** Core instrument attributes, schedules, cash flows, and deterministic prices use `Decimal` with explicit `ROUND_HALF_UP` quantization.
- **Explicit Day-Count Registry:** Central convention registry covering all 7 supported market conventions and ICMA reference periods.
- **Safeguarded Numerical Root-Finding:** Bracketed `scipy.optimize.brentq` solver with iteration bounds and explicit convergence reporting.
- **Database Immutability & Versioning:** 7 PostgreSQL triggers enforce immutability across market observations, yield curves, curve nodes, credit spreads, and snapshots (Alembic revision `068499c9c43c`).
- **Historical Reproducibility:** Valuation replay pins exact immutable market snapshots so past valuations remain auditable.
- **Reference & Property Testing:** Automated Hypothesis property tests, adversarial edge-case suites, PostgreSQL integration tests, and `QuantLib 1.44` cross-validation.
- **Reproducible Packaging:** Pinned `uv.lock` and `package-lock.json`, non-root production `Dockerfile`, and Docker Compose health-checked local stack.

---

## Run Locally

### Prerequisites
- **Python 3.12** & **[uv](https://docs.astral.sh/uv/)** (`>= 0.9`)
- **Node.js 20+** & **npm**
- **Docker** and **Docker Compose**

### 1. Configure Environment
```bash
cp .env.example .env
# Windows PowerShell: Copy-Item .env.example .env
```
Edit `.env` to set your local `POSTGRES_PASSWORD` (keep `.env` untracked).

### 2. Start PostgreSQL, Migrate & Run Backend
```bash
uv sync
docker compose up -d postgres
uv run alembic upgrade head
uv run uvicorn bondiq.main:app --reload --host 0.0.0.0 --port 8001
```
Or start both PostgreSQL and the API container together with Docker Compose:
```bash
docker compose up --build
```

### 3. Start Frontend (`frontend/`)
```bash
cd frontend
cp .env.example .env
npm install
npm run dev
```
Open **`http://localhost:5173`** (Vite proxies `/api` and `/health` to `http://127.0.0.1:8001`).

### 4. Run Tests & Linters
```bash
# Backend lint & full test suite (requires local PostgreSQL running)
uv run ruff check .
uv run pytest -q

# Frontend lint, unit/integration tests & production build
cd frontend
npm run lint
npm run test
npm run build
```

---

## Testing & Verification

Latest verified checks in this repository:
- **Backend (`uv run pytest -q`):** `222 passed` (unit, Hypothesis property, adversarial, QuantLib 1.44 reference, and PostgreSQL integration tests)
- **Backend Lint (`uv run ruff check .`):** `All checks passed!`
- **Frontend Tests (`npm run test`):** `6 passed` (`tests/app.test.tsx` via Vitest)
- **Frontend Lint (`npm run lint`):** `0 warnings, 0 errors` (`oxlint`)
- **Frontend Build (`npm run build`):** `tsc -b && vite build` succeeded cleanly
- **Live Cloud Deployment:** Verified `/health` and `/health/ready` (`HTTP 200`), CORS preflight (`https://bondiq.vercel.app`), Neon migration head `068499c9c43c`, and live pricing/risk/scenario/batch API responses.

---

## Scope & Limitations

- **Fixed-rate bullet bonds only:** Callable, puttable, floating-rate, and amortizing structures are out of scope.
- **Unadjusted contractual dates:** Business-day holiday calendar adjustments are not applied.
- **Additive spread proxy:** Market-aware resolution applies an additive spread convention with explicit par-yield flags rather than full par-to-zero bootstrapping or a calibrated Z-spread solver.
- **Synthetic market data:** Included sample dataset (`data/us_treasury_synthetic_sample.json`) is explicitly tagged `SYNTHETIC_DATASET`.
- **No authentication / RBAC:** Intended as a single-tenant engineering evaluation platform.
- **Session-based UI history:** Frontend valuation history is tracked in the active browser session rather than a separate server-side audit log table.

---

## Documentation & Demo

| Document | Description |
|---|---|
| [Demo Walkthrough](docs/demo_script.md) | Step-by-step live demo script covering all 6 UI workflows |
| [System Architecture](docs/architecture.md) | Backend layers, API design, and database schema overview |
| [Technical Defence](docs/technical_defence.md) | Design decisions, financial invariants, and trade-offs |
| [Pricing Methodology](docs/pricing_methodology.md) | Clean/dirty pricing, accrued interest, and YTM solver math |
| [Risk Metrics](docs/risk_metrics.md) | Duration, convexity, and DV01 formulations |
| [Financial Conventions](docs/financial_conventions.md) | Day-count formulas and reference period rules |
| [Schedule Generation](docs/schedule_generation.md) | Stub handling, EOM rules, and deterministic date generation |
| [Yield Curve & Market Data](docs/yield_curve_methodology.md) | Interpolation, curve semantics, and [Market Data Architecture](docs/market_data_architecture.md) |
| [Market-Aware Valuation](docs/market_aware_valuation_methodology.md) | Snapshot resolution, replay, and observed price comparison |
| [Analytics & Benchmarks](docs/quantitative_analytics_and_performance.md) | Scenario grids, batch isolation, caching, and benchmark results |
| [Frontend Architecture](docs/frontend_architecture.md) | React UI structure, state management, and accessibility audit |
| [Security Review](docs/security_review.md) | Input validation, CORS, secret handling, and production hardening |
