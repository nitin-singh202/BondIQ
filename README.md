<div align="center">

# BondIQ

### High-Precision Bond Pricing, Risk Analytics & Market Intelligence

*Yubi Engineering Challenge — Problem 1: High-Precision Bond Pricing Engine*

[![Live App](https://img.shields.io/badge/Live_App-bondiq.vercel.app-0F766E?style=for-the-badge&logo=vercel&logoColor=white)](https://bondiq.vercel.app)
[![Demo Video](https://img.shields.io/badge/Demo_Video-YouTube-DC2626?style=for-the-badge&logo=youtube&logoColor=white)](https://youtu.be/JV-lT44vowU)
[![Backend API](https://img.shields.io/badge/API-Render_Docker-46E3B7?style=for-the-badge&logo=render&logoColor=black)](https://bondiq-59fy.onrender.com)

![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?style=flat-square&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.135-009688?style=flat-square&logo=fastapi&logoColor=white)
![React 19](https://img.shields.io/badge/React-19-61DAFB?style=flat-square&logo=react&logoColor=black)
![TypeScript](https://img.shields.io/badge/TypeScript-5.x-3178C6?style=flat-square&logo=typescript&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16%20%2F%20Neon-4169E1?style=flat-square&logo=postgresql&logoColor=white)
![QuantLib](https://img.shields.io/badge/QuantLib-1.44_Validated-1F2937?style=flat-square)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?style=flat-square&logo=docker&logoColor=white)

<br />

<img src="Photos/image.png" alt="BondIQ Executive Overview" width="92%" />

*BondIQ Executive Overview — live API & PostgreSQL readiness, stored yield curves, synthetic market-data disclosures, and session valuation activity.*

</div>

---

## Overview

**BondIQ** is a full-stack fixed-income valuation and risk analytics platform for fixed-rate bullet bonds. In bond markets, small discrepancies in day-count fractions, coupon stub schedules, or accrued interest compound into material pricing errors. BondIQ addresses this with a deterministic, `Decimal`-driven pricing core cross-validated against `QuantLib 1.44`, a safeguarded `brentq` yield-to-maturity solver, and analytical risk sensitivities—paired with immutable market-data snapshots for reproducible historical replay and batch pricing.

---

## Core Capabilities

| Domain | Implemented Capabilities |
|---|---|
| **Deterministic Pricing** | Convention-aware accrued interest, clean & dirty prices, and full cash-flow schedules (`ANNUAL`, `SEMIANNUAL`, `QUARTERLY`, `MONTHLY`) |
| **Day-Count & Schedules** | 7 conventions (`ACT/360`, `ACT/365_FIXED`, `ACT/ACT_ISDA`, `ACT/ACT_ICMA`, `30/360_US`, `30E/360`, `30E/360_ISDA`), `FORWARD`/`BACKWARD` schedules, `SHORT`/`LONG` stubs, and EOM rules |
| **YTM & Risk Analytics** | Safeguarded `scipy.optimize.brentq` YTM solver, Macaulay & modified duration, analytical convexity, central-difference DV01, `-200/+200 bps` scenarios, and exact vs. Taylor sensitivity grids |
| **Market Intelligence** | Provenance-tracked observations, quality flags (`VALID`, `SUSPECT`, `INVALID`, `STALE`), `PAR_YIELD` / `ZERO_RATE` curves, linear & continuous-zero interpolation, and `Z`/`I`/`G` spreads |
| **Valuation Replay & Batch** | Snapshot-pinned market-aware valuation, theoretical vs. observed comparison, historical replay, `lru_cache(maxsize=4096)` schedule caching, NumPy vectorized pricing, and error-isolated batches up to `1000` bonds |

---

## Architecture

```mermaid
flowchart LR
    UI["React 19 + Vite UI (Vercel)"] -->|HTTPS JSON + CORS| API["FastAPI Backend (Render / Docker)"]
    subgraph Core["Deterministic Financial Core"]
        Domain["Domain & Schedule Engine (Decimal, 7 Day-Counts)"]
        Pricing["Pricer, YTM Solver & Risk (brentq, Duration, DV01)"]
        Analytics["Batch & Scenario Engine (LRU Cache, NumPy)"]
    end
    subgraph Market["Market & Persistence"]
        MarketSvc["Curves, Spreads & Valuation Resolver"]
        DB["PostgreSQL / Neon (SQLAlchemy 2 + Alembic + 7 Immutability Triggers)"]
    end
    API --> Core
    API --> MarketSvc
    Domain --> DB
    MarketSvc --> DB
```

BondIQ strictly separates **deterministic pricing** (`domain`, `conventions`, `schedule`, `cashflows`, `pricing`) from **market data** (`market_data`, `market_valuation`). Core valuation depends only on contractual terms, settlement date, and yield; market-aware workflows resolve reference yields from versioned curves and immutable snapshots before delegating to the same pricing engine.

---

## Technology Stack

| Layer | Stack |
|---|---|
| **Backend** | Python 3.12 · FastAPI · Uvicorn · Pydantic 2.x · Pydantic Settings |
| **Frontend** | React 19 · TypeScript · Vite · Tailwind CSS v4 · Recharts · TanStack Query · Zod |
| **Database** | PostgreSQL (16.8 local / Neon Serverless in production) · SQLAlchemy 2.x · psycopg 3 · Alembic |
| **Quantitative** | Python `Decimal` (`ROUND_HALF_UP`) · SciPy (`brentq`) · NumPy · QuantLib 1.44 (reference validation) |
| **Quality & Ops** | pytest · Hypothesis · HTTPX · Vitest · Testing Library · Ruff · oxlint · `uv` · Docker Compose |

---

## Engineering Highlights

- **Exact Decimal Arithmetic:** Instrument terms, schedules, cash flows, and core prices use `Decimal` with explicit `ROUND_HALF_UP` quantization.
- **Safeguarded Root-Finding:** Bracketed `scipy.optimize.brentq` YTM solver with iteration limits and convergence status reporting.
- **Database-Enforced Immutability:** 7 PostgreSQL triggers prevent mutation of stored market observations, yield curves, curve nodes, credit spreads, and snapshots (Alembic revision `068499c9c43c`).
- **Historical Reproducibility:** Market-aware valuations pin immutable snapshots so past runs can be replayed identically.
- **Reference & Property Verification:** Automated Hypothesis property tests, adversarial suites, PostgreSQL integration tests, and `QuantLib 1.44` cross-validation.
- **Containerized Reproducibility:** Pinned `uv.lock` and `package-lock.json`, non-root production `Dockerfile`, and health-checked Docker Compose stack.

---

## Testing & Verification

| Check | Result | Scope |
|---|---|---|
| **Backend Suite** (`uv run pytest -q`) | `222 passed` | Unit, Hypothesis property, adversarial, QuantLib 1.44, PostgreSQL integration |
| **Backend Lint** (`uv run ruff check .`) | `All checks passed!` | Application source, tests, and benchmarks |
| **Frontend Suite** (`npm run test`) | `6 passed` | End-to-end mocked UI workflows via Vitest + Testing Library |
| **Frontend Lint & Build** | `0 warnings, 0 errors` | `oxlint` + `tsc -b && vite build` |
| **Cloud Deployment** | `HTTP 200` Live | Render `/health` & `/health/ready`, Vercel SPA, Neon `068499c9c43c`, CORS verified |

---

## Run Locally

**Prerequisites:** Python 3.12, [`uv`](https://docs.astral.sh/uv/) (`>= 0.9`), Node.js 20+, Docker & Docker Compose.

```bash
# 1. Configure environment (set a local POSTGRES_PASSWORD in .env)
cp .env.example .env

# 2. Start PostgreSQL, apply migrations & launch backend (http://localhost:8001)
uv sync
docker compose up -d postgres
uv run alembic upgrade head
uv run uvicorn bondiq.main:app --reload --host 0.0.0.0 --port 8001
```

```bash
# 3. Start frontend (http://localhost:5173)
cd frontend
cp .env.example .env
npm install
npm run dev
```

<details>
<summary><strong>Docker Compose full-stack & verification commands</strong></summary>

```bash
# Start PostgreSQL + FastAPI API together
docker compose up --build

# Backend lint & full test suite (requires PostgreSQL running)
uv run ruff check .
uv run pytest -q

# Frontend lint, tests & production build
cd frontend
npm run lint
npm run test
npm run build
```

</details>

---

## Scope & Limitations

- **Fixed-rate bullet bonds only:** Callable, puttable, floating-rate, and amortizing structures are out of scope.
- **Unadjusted contractual dates:** Business-day holiday calendar adjustments are not applied.
- **Additive spread proxy:** Market-aware resolution applies an additive spread convention with explicit par-yield flags rather than full par-to-zero bootstrapping or a calibrated Z-spread solver.
- **Synthetic market data:** Committed sample data (`data/us_treasury_synthetic_sample.json`) is explicitly tagged `SYNTHETIC_DATASET`.
- **No authentication / RBAC:** Designed as a single-tenant evaluation platform; frontend valuation history is scoped to the active browser session.

---

## Documentation & Demo

| Document | Focus |
|---|---|
| [Demo Walkthrough](docs/demo_script.md) | Step-by-step evaluator script across all 6 UI workflows |
| [System Architecture](docs/architecture.md) | Backend layers, API contracts, and PostgreSQL schema |
| [Technical Defence](docs/technical_defence.md) | Financial invariants, design choices, and trade-offs |
| [Pricing Methodology](docs/pricing_methodology.md) | Clean/dirty pricing, accrued interest, and YTM solver math |
| [Risk Metrics](docs/risk_metrics.md) | Duration, convexity, and DV01 formulations |
| [Financial Conventions](docs/financial_conventions.md) | Day-count formulas and ICMA reference periods |
| [Schedule Generation](docs/schedule_generation.md) | Stub handling, EOM rules, and date generation |
| [Yield Curve & Market Data](docs/yield_curve_methodology.md) | Interpolation, curve semantics, and [Market Data Architecture](docs/market_data_architecture.md) |
| [Market-Aware Valuation](docs/market_aware_valuation_methodology.md) | Snapshot resolution, replay, and price comparison |
| [Analytics & Benchmarks](docs/quantitative_analytics_and_performance.md) | Scenario grids, batch isolation, caching, and benchmarks |
| [Frontend Architecture](docs/frontend_architecture.md) | React UI architecture, state management, and accessibility audit |
| [Security Review](docs/security_review.md) | Input validation, CORS, secret handling, and production hardening |
