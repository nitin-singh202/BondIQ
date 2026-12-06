# BondIQ

Quantitative bond pricing and market intelligence platform built for the **Yubi Engineering Campus Challenge** (**Problem 1 — High-Precision Bond Pricing Engine**).

## Current Milestone Status

**Milestone 9: Full-Stack Integration, Reliability & Submission Readiness** (M1–M9 Complete)

### Implemented Capabilities (M1–M9)
- **M8/M9 — Institutional React Frontend & Full-Stack Integration:** 6-page dark institutional analytics UI (`frontend/` — React 19, TypeScript, Vite, Tailwind CSS v4, Recharts, TanStack Query, Zod), WCAG 2.1 AA audited (`0` axe-core violations), desktop (`1440×900`) & mobile (`390×844`) verified ([docs/frontend_architecture.md](docs/frontend_architecture.md), [docs/demo_script.md](docs/demo_script.md))
- **M7 — Production Hardening & Readiness:** Environment-aware OpenAPI/Docs gating in `production`, global sanitized `500` exception handler, explicit `get_db` rollback-on-error, architecture/security/defence documentation ([docs/architecture.md](docs/architecture.md), [docs/security_review.md](docs/security_review.md), [docs/technical_defence.md](docs/technical_defence.md))
- **M6 — Quantitative Analytics & Performance:** Parallel yield-shift scenarios (`POST /api/v1/analytics/scenarios`), price-yield sensitivity grids (`POST /api/v1/analytics/sensitivity`), ordered error-isolated batch pricing (`POST /api/v1/pricing/batch`), bounded `lru_cache(maxsize=4096)` schedule/cash-flow caching, NumPy `vectorized_dirty_prices`, and reproducible benchmarks ([docs/quantitative_analytics_and_performance.md](docs/quantitative_analytics_and_performance.md))

### Implemented in Milestone 5
- Market-aware valuation orchestration (`src/bondiq/market_valuation/`) connecting M2 instruments, M3 deterministic pricing/risk, and M4 curves/spreads/snapshots
- Reference-yield resolver with strict currency, compounding, extrapolation, and spread-type validation (`src/bondiq/market_valuation/resolver.py`)
- Historical snapshot replay (`replay_historical_valuation`) and clean/dirty market price comparison (`compare_market_valuation`, see [docs/market_aware_valuation_methodology.md](docs/market_aware_valuation_methodology.md))
- API endpoints: `POST /api/v1/market-valuation/resolve-yield`, `/value`, `/replay`, `/compare`

### Implemented in Milestone 4
- Market data provenance (`MarketDataSource`), normalized observations (`MarketDataObservation`), and data quality evaluation (`VALID`, `SUSPECT`, `INVALID`, `STALE`) (`src/bondiq/market_data/`)
- Committed offline synthetic US Treasury sample dataset (`data/us_treasury_synthetic_sample.json`, clearly labeled `SYNTHETIC_DATASET`)
- Immutable reference yield curve construction (`PAR_YIELD` vs `ZERO_RATE`/`SPOT_RATE` semantics) and linear / continuous-zero interpolation with explicit extrapolation opt-in (`src/bondiq/market_data/curves.py`, `interpolation.py`, see [docs/yield_curve_methodology.md](docs/yield_curve_methodology.md))
- Credit spread observations (`Z_SPREAD`, `I_SPREAD`, `G_SPREAD`; `1 bp = 0.0001`), bond-to-curve mapping, and immutable historical snapshots (`src/bondiq/market_data/spreads.py`, `mapping.py`, see [docs/market_data_architecture.md](docs/market_data_architecture.md))
- PostgreSQL persistence via Alembic migration `36c7d0298ff7` and API endpoints under `/api/v1/market-data/*`, `/api/v1/curves/*`, and `/api/v1/credit-spreads`

### Implemented in Milestone 3
- Convention-aware accrued interest across all 7 day-count conventions (`src/bondiq/pricing/accrued_interest.py`)
- Deterministic clean/dirty discounted cash-flow pricing (`src/bondiq/pricing/pricer.py`, `discounting.py`, see [docs/pricing_methodology.md](docs/pricing_methodology.md))
- Safeguarded YTM root-finder using `scipy.optimize.brentq` (`src/bondiq/pricing/yield_solver.py`)
- Macaulay duration, Modified duration, analytical Convexity, and central-difference DV01 (`src/bondiq/pricing/duration.py`, `convexity.py`, `dv01.py`, see [docs/risk_metrics.md](docs/risk_metrics.md))
- Pricing API endpoints: `POST /api/v1/pricing/price`, `/api/v1/pricing/ytm`, `/api/v1/pricing/risk`, `/api/v1/pricing/analytics`
- Unit, Hypothesis property, adversarial, PostgreSQL API integration, and `QuantLib==1.44` cross-validation tests

### Implemented in Milestone 1 & 2
- Python 3.12 + FastAPI application factory and ASGI lifecycle (`src/bondiq/main.py`)
- Environment-validated configuration via Pydantic Settings (`src/bondiq/config.py`)
- Structured JSON logging with health-check access-log filtering (`src/bondiq/core/logging.py`)
- Pooled SQLAlchemy 2.x PostgreSQL engine, session factory, and request-scoped `get_db` dependency (`src/bondiq/database.py`, `src/bondiq/dependencies.py`)
- Declarative base metadata (`src/bondiq/models/base.py`) and Alembic migration setup (`alembic.ini`, `migrations/`)
- Liveness (`GET /health`) and PostgreSQL readiness (`GET /health/ready`) endpoints (`src/bondiq/api/health.py`)
- Reproducible dependency pinning via `uv` and `uv.lock`
- Containerized PostgreSQL 16.8 + FastAPI stack via Docker and Docker Compose

### Implemented in Milestone 2
- Immutable `BondInstrument` domain model with strict `Decimal` and `date` validation (`src/bondiq/domain/`)
- Supported coupon frequencies: `ANNUAL` (1), `SEMIANNUAL` (2), `QUARTERLY` (4), `MONTHLY` (12)
- Day-count convention engine & central registry (`src/bondiq/conventions/`): `ACT/360`, `ACT/365_FIXED`, `ACT/ACT_ISDA`, `ACT/ACT_ICMA`, `30/360_US`, `30E/360`, `30E/360_ISDA` (see [docs/financial_conventions.md](docs/financial_conventions.md))
- Deterministic `FORWARD` and `BACKWARD` coupon schedule generator with `SHORT`/`LONG` stub handling, `end_of_month_rule`, and ICMA reference periods (`src/bondiq/schedule/`, see [docs/schedule_generation.md](docs/schedule_generation.md))
- Deterministic bullet bond cash-flow generator using `Decimal.quantize` with `ROUND_HALF_UP` (`src/bondiq/cashflows/`)
- PostgreSQL persistence (`bond_instruments` table via Alembic revision `798e82ef679e`) and `BondRepository` (`src/bondiq/models/bond.py`, `src/bondiq/repositories/bond_repository.py`)
- Bond API endpoints (`POST /api/v1/bonds`, `GET /api/v1/bonds/{bond_id}`, `GET /api/v1/bonds/{bond_id}/schedule`, `GET /api/v1/bonds/{bond_id}/cashflows`)
- Unit, Hypothesis property-based, adversarial, PostgreSQL integration, and QuantLib 1.44 reference validation tests (`tests/`)

### Known Limitations & Intentional Scope Boundaries
- Fixed-rate bullet bonds only (no callable, puttable, floating-rate, or amortizing bonds)
- Unadjusted contractual coupon dates (no business-day holiday calendar adjustments)
- No full par-to-zero curve bootstrapping or calibrated Z-spread solver (additive spread convention with explicit par-yield flags)
- Committed sample market data (`data/us_treasury_synthetic_sample.json`) is explicitly synthetic (`SYNTHETIC_DATASET`)
- NumPy vectorization evaluates unrounded `float64` dirty prices; M3 remains the single authoritative pricing implementation
- Frontend UI, authentication/RBAC, and ML/demand-elasticity modules: frontend UI is implemented in `frontend/` (M8); authentication/RBAC and ML/demand-elasticity remain out of scope for M1–M9

---

## Technology Stack

- **Language:** Python 3.12
- **Web Framework:** FastAPI + Uvicorn
- **Database:** PostgreSQL 16.8
- **ORM & Migrations:** SQLAlchemy 2.x + psycopg 3 + Alembic
- **Validation & Config:** Pydantic 2.x + Pydantic Settings
- **Testing & Linting:** pytest + HTTPX + Ruff
- **Packaging & Containers:** uv (`uv.lock`) + Docker Compose

---

## Repository Structure

```text
BondIQ/
├── README.md
├── AI_AUDIT.md
├── .gitignore
├── .dockerignore
├── .env.example
├── pyproject.toml
├── uv.lock
├── Dockerfile
├── docker-compose.yml
├── alembic.ini
├── Makefile
├── src/
│   └── bondiq/
│       ├── __init__.py
│       ├── main.py
│       ├── config.py
│       ├── database.py
│       ├── dependencies.py
│       ├── api/
│       │   ├── __init__.py
│       │   └── health.py
│       ├── models/
│       │   ├── __init__.py
│       │   └── base.py
│       └── core/
│           ├── __init__.py
│           └── logging.py
├── migrations/
│   ├── env.py
│   ├── script.py.mako
│   └── versions/
└── tests/
    ├── conftest.py
    ├── test_health.py
    ├── test_config.py
    └── test_database.py
```

---

## Prerequisites

- **Python 3.12** (or `uv`, which can provision Python 3.12 automatically)
- **uv** (`>= 0.9`)
- **Docker** and **Docker Compose**
- *(Optional)* GNU `make` (on Windows without `make`, run the `uv run ...` commands directly)

---

## Environment Setup

1. Copy the example environment file:

   ```bash
   cp .env.example .env
   ```

   On Windows PowerShell:

   ```powershell
   Copy-Item .env.example .env
   ```

2. Edit `.env` and set a local `POSTGRES_PASSWORD` (never commit `.env` to Git).

---

## Local Installation & Running

Install dependencies from the lockfile:

```bash
uv sync
# or: make install
```

Start PostgreSQL (via Docker Compose):

```bash
docker compose up -d postgres
```

Apply database migrations:

```bash
uv run alembic upgrade head
# or: make db-upgrade
```

Run the FastAPI server locally:

```bash
uv run uvicorn bondiq.main:app --reload --host 0.0.0.0 --port 8000
# or: make run
```

---

## Docker Compose Execution

Build and start both PostgreSQL and the FastAPI API:

```bash
docker compose up --build
```

The `api` service waits for `postgres` to pass its `pg_isready` health check before starting.

To stop the services:

```bash
docker compose down
```

---

## API Endpoints

### `GET /health`
Liveness probe. Does not query the database.

Response (`200 OK`):
```json
{
  "status": "ok",
  "service": "bondiq-api",
  "version": "0.1.0"
}
```

### `GET /health/ready`
Readiness probe. Executes `SELECT 1` against PostgreSQL.

Response when PostgreSQL is reachable (`200 OK`):
```json
{
  "status": "ready",
  "database": "connected"
}
```

Response when PostgreSQL is unreachable (`503 Service Unavailable`):
```json
{
  "status": "unavailable",
  "database": "unreachable"
}
```

### Milestone 6 Quantitative Analytics & Batch Pricing Endpoints
- `POST /api/v1/analytics/scenarios`: Deterministic parallel yield-shift scenario repricing via M3 alongside duration/convexity approximations.
- `POST /api/v1/analytics/sensitivity`: Configurable price-yield sensitivity grid around a central yield.
- `POST /api/v1/pricing/batch`: Deterministic batch bond pricing (`DEFAULT_MAX_BATCH_SIZE = 1000`) with ordered results and per-item error isolation.

Run reproducible performance benchmarks:
```bash
uv run python benchmarks/run_benchmarks.py
```
See [docs/quantitative_analytics_and_performance.md](docs/quantitative_analytics_and_performance.md) for measured throughput, latency percentiles, and caching details.

### Frontend Quick Start (`frontend/`)
```bash
cd frontend
cp .env.example .env
npm install
npm run dev      # http://127.0.0.1:5173 (proxies /api & /health -> http://127.0.0.1:8001)
npm test         # Vitest + Testing Library suite
npm run build    # tsc -b && vite build
```
See [docs/frontend_architecture.md](docs/frontend_architecture.md) and [docs/demo_script.md](docs/demo_script.md) for the complete evaluator walkthrough.

---

## Running Tests & Linter

Run unit tests only (no PostgreSQL required):

```bash
uv run pytest -m "not integration"
# or: make test-unit
```

Run the full suite including live PostgreSQL integration tests (requires PostgreSQL running and `.env` or `POSTGRES_*` / `TEST_POSTGRES_*` environment variables set):

```bash
uv run pytest
# or: make test
```

Run Ruff linter:

```bash
uv run ruff check src tests
# or: make lint
```

---

## Developer Commands (`Makefile`)

| Command | Equivalent | Description |
|---|---|---|
| `make install` | `uv sync` | Install pinned dependencies into `.venv` |
| `make run` | `uv run uvicorn bondiq.main:app --reload --host 0.0.0.0 --port 8000` | Start local development API server |
| `make test` | `uv run pytest` | Run all unit and integration tests |
| `make test-unit` | `uv run pytest -m "not integration"` | Run isolated unit tests only |
| `make lint` | `uv run ruff check src tests` | Run Ruff linter |
| `make db-upgrade` | `uv run alembic upgrade head` | Apply pending Alembic migrations |
| `make db-revision MSG="..."` | `uv run alembic revision --autogenerate -m "..."` | Generate a new Alembic migration |

---

## Troubleshooting

- **Missing `.env` or credentials on startup:** Pydantic Settings raises a `ValidationError` for `postgres_user` / `postgres_password`. Ensure `.env` exists or the `POSTGRES_*` environment variables are exported.
- **`/health/ready` returns 503:** Verify PostgreSQL is running and healthy (`docker compose ps`) and that `POSTGRES_HOST` / `POSTGRES_PORT` match your target (`localhost` when running locally, `postgres` inside Docker Compose).
- **Port 5432 or 8000 already in use:** Stop conflicting local PostgreSQL/API processes or override `POSTGRES_PORT` / `API_PORT` in `.env`.
