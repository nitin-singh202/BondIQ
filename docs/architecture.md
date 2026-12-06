# BondIQ System Architecture

## 1. High-Level System Architecture

BondIQ is a deterministic fixed-rate bullet bond pricing, risk analytics, market-data, and historical valuation replay backend built with Python 3.12, FastAPI, SQLAlchemy 2, Alembic, and PostgreSQL 16.

```mermaid
flowchart TB
    Client["HTTP Client / API Consumer"] --> FastAPI["FastAPI Application (src/bondiq/main.py)"]
    FastAPI --> Routers["API Routers (src/bondiq/api/)"]
    Routers --> Schemas["Pydantic v2 Schemas (src/bondiq/schemas/)"]
    Routers --> Services["Domain & Analytical Services"]

    subgraph Services["Core Engines & Services"]
        M2["M2: Domain, Conventions & Schedules<br/>(domain/, conventions/, schedule/, cashflows/)"]
        M3["M3: Deterministic Pricing & Risk<br/>(pricing/)"]
        M4["M4: Market Data, Curves & Snapshots<br/>(market_data/)"]
        M5["M5: Market-Aware Valuation & Replay<br/>(market_valuation/)"]
        M6["M6: Scenarios, Sensitivity, Batch & Cache<br/>(analytics/)"]
    end

    M6 --> M3
    M5 --> M4
    M5 --> M3
    M3 --> M2

    Routers --> Repos["Repositories (src/bondiq/repositories/)"]
    Repos --> Models["SQLAlchemy 2 ORM Models (src/bondiq/models/)"]
    Models --> PG["PostgreSQL 16 + 7 Immutability Triggers"]
```

## 2. Backend Module Responsibilities

| Module | Milestone | Responsibility |
|---|---|---|
| `src/bondiq/config.py`, `database.py`, `dependencies.py`, `core/` | M1 | Typed `pydantic-settings` config, pooled SQLAlchemy 2 engine, request-scoped `get_db` with rollback-on-error, structured logging. |
| `src/bondiq/domain/`, `conventions/`, `schedule/`, `cashflows/` | M2 | Immutable `BondInstrument`, 7 day-count conventions (`ACT/360`, `ACT/365_FIXED`, `ACT/ACT_ISDA`, `ACT/ACT_ICMA`, `30/360_US`, `30E/360`, `30E/360_ISDA`), forward/backward schedules, short/long stubs, EOM rules, currency-rounded cash flows. |
| `src/bondiq/pricing/` | M3 | Accrued interest, dirty/clean pricing, Brent YTM root-finding (`scipy.optimize.brentq`), Macaulay & Modified Duration, Convexity, DV01. |
| `src/bondiq/market_data/` | M4 | Observation ingestion, staleness/quality classification, versioned reference yield curves (`PAR_YIELD` / `ZERO_RATE`), linear/log-DF interpolation, credit spreads, bond-to-curve mapping, immutable snapshots. |
| `src/bondiq/market_valuation/` | M5 | Reference yield resolution (`resolver.py`), market-aware valuation delegating to M3 (`valuation_service.py`), clean/dirty price comparison (`comparison.py`), bit-for-bit historical replay. |
| `src/bondiq/analytics/` | M6 | Parallel yield-shift scenarios (`scenario_service.py`), sensitivity grids (`sensitivity_service.py`), error-isolated batch pricing (`batch_service.py`), bounded `lru_cache` + NumPy `vectorized_dirty_prices` (`performance.py`). |
| `src/bondiq/models/`, `repositories/`, `migrations/` | M1–M4 | PostgreSQL persistence and Alembic migrations (`e80dfb55b8d5` -> `798e82ef679e` -> `36c7d0298ff7` -> `068499c9c43c`). |

## 3. Request-to-Response Flow & Market-Aware Valuation

Every API request enters FastAPI (`create_app`), validates payloads via Pydantic v2 schemas, acquires a request-scoped SQLAlchemy `Session` via `get_db`, delegates to domain services, and maps `BondDomainError` subclasses to HTTP `422` (or `404` for missing entities) while catching unexpected errors in a sanitized `500` handler.

```mermaid
sequenceDiagram
    participant C as Client
    participant API as FastAPI /market-valuation/value
    participant Repo as Bond & MarketData Repos
    participant Res as M5 Yield Resolver
    participant M3 as M3 Pricing & Risk Engine
    participant DB as PostgreSQL

    C->>API: POST /api/v1/market-valuation/value (bond_id, settlement_date, snapshot_id)
    API->>Repo: Fetch BondInstrument & MarketDataSnapshot
    Repo->>DB: SELECT bond + pinned snapshot curves/spreads
    DB-->>Repo: Immutable Bond + Snapshot records
    API->>Res: resolve_valuation_yield(bond, curve, spread, snapshot)
    Res-->>API: ResolvedYield(base_yield, spread, total_yield, provenance)
    API->>M3: calculate_bond_analytics(bond, settlement_date, total_yield)
    M3-->>API: PriceResult + RiskMetricsResult
    API-->>C: 200 OK (Valuation + Provenance + M3 Metrics)
```

## 4. Historical Replay, Batching, Persistence & Caching

- **Historical Valuation Replay:** Snapshots pin exact `yield_curve_id` and `market_data_observation_id` versions via `snapshot_curve_links` and `snapshot_observation_links`. Replaying a historical valuation uses only snapshot-pinned curves and spreads as of `valuation_date`, ensuring later market ingestions cannot alter historical outputs.
- **PostgreSQL Immutability Enforcement:** Migration `068499c9c43c` installs 7 `BEFORE UPDATE OR DELETE` triggers (`trg_market_data_observations_immutable`, `trg_yield_curves_immutable`, `trg_yield_curve_nodes_immutable`, `trg_credit_spread_observations_immutable`, `trg_market_data_snapshots_immutable`, `trg_snapshot_curve_links_immutable`, `trg_snapshot_observation_links_immutable`) that raise exceptions on direct SQL mutations.
- **Batch Processing:** `POST /api/v1/pricing/batch` loads all unique `bond_id`s in a single `BondRepository.get_by_ids` query (preventing N+1 queries), enforces `DEFAULT_MAX_BATCH_SIZE = 1000`, preserves input `index` ordering, and isolates missing-bond or domain errors per item.
- **Caching & Vectorization:** `performance.py` caches `(bond,)` schedules and cash flows in bounded `functools.lru_cache(maxsize=4096)` (returning a fresh `list` copy of cash flows so callers cannot mutate cached tuples). `vectorized_dirty_prices` provides NumPy float64 evaluation across yield grids for pre-extracted cash flows and compounding periods, while M3 remains the single authoritative pricing implementation.

## 5. Runtime Dependencies

Pinned in `pyproject.toml` and `uv.lock`: `fastapi==0.115.12`, `uvicorn[standard]==0.34.0`, `pydantic==2.10.6`, `pydantic-settings==2.8.1`, `sqlalchemy==2.0.38`, `psycopg[binary]==3.2.5`, `alembic==1.14.1`, `scipy==1.15.2` (with `numpy==2.4.6`). No external SaaS or runtime internet APIs are required.
