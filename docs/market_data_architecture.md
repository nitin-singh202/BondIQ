# BondIQ — Market Data Architecture

## 1. Separation of Concerns
Market data is strictly decoupled from Milestone 3's deterministic pricing engine:
- **Domain (`src/bondiq/market_data/`):** Pure Python immutable dataclasses (`MarketDataSource`, `MarketDataObservation`, `ReferenceYieldCurve`, `CreditSpreadObservation`, `MarketDataSnapshot`) with no FastAPI or SQLAlchemy dependencies.
- **Persistence (`src/bondiq/models/market_data.py`, `src/bondiq/repositories/market_data_repository.py`):** Relational PostgreSQL tables using `NUMERIC` for decimal yields/spreads/tenors, timezone-aware timestamps, foreign keys, uniqueness constraints, and check constraints.
- **API (`src/bondiq/api/market_data.py`, `curves.py`, `spreads.py`):** Versioned `/api/v1` endpoints with Pydantic v2 schemas and explicit unit fields.

## 2. Ingestion Lifecycle & Provenance
1. `MarketDataSource` records origin (`OFFICIAL_GOVERNMENT`, `CENTRAL_BANK`, `PUBLIC_DATASET`, `SYNTHETIC_DATASET`, `MANUAL`), `dataset_version`, `data_timestamp`, and `retrieved_at`.
2. `prepare_observations_for_ingestion` normalizes yields (`DECIMAL_YIELD`, `PERCENT_YIELD`, `BASIS_POINTS`) and tenors (`YEARS`, `MONTHS`), assigns `DataQualityStatus` (`VALID`, `INVALID`, `STALE`), and enforces uniqueness by `(source_id, dataset_version, instrument_id, observation_date, maturity_date)`.
3. Idempotent re-ingestion is supported via `skip_duplicates=True`; otherwise duplicates raise `DuplicateObservationError` (HTTP 409).

## 3. Historical Snapshots
`MarketDataSnapshot` links exact immutable `curve_ids` and `observation_ids` via `snapshot_curve_links` and `snapshot_observation_links` along with a `quality_summary`. Adding new observations or curve versions never mutates existing snapshots.
