# BondIQ Security Review

> **Scope Note:** This review reflects static code inspection, configuration/container checks, and local `pip-audit` verification against `uv.lock`. The application has **not** undergone external penetration testing or formal production certification.

## 1. Summary of Findings & Remediations

### F-01: Swagger / OpenAPI Docs Exposed in Production Mode
- **Severity:** Medium
- **Affected Component:** `src/bondiq/main.py` (`create_app`)
- **Evidence:** `FastAPI(...)` previously left `docs_url="/docs"`, `redoc_url="/redoc"`, and `openapi_url="/openapi.json"` enabled regardless of `ENVIRONMENT`.
- **Remediation:** Updated `create_app` to set `docs_url=None`, `redoc_url=None`, and `openapi_url=None` when `environment == "production"`.
- **Verification Method:** Added `test_production_mode_disables_openapi_and_docs_endpoints` in `tests/unit/test_security_and_reliability.py` verifying `404` in production and `200` in development.
- **Remaining Risk:** Low; API authentication/authorization is intentionally out of scope for the current backend challenge milestone and would be added at an API gateway or middleware layer before public exposure.

### F-02: Missing Global Unhandled Exception Sanitizer
- **Severity:** Medium
- **Affected Component:** `src/bondiq/main.py`
- **Evidence:** No global `@application.exception_handler(Exception)` existed to guarantee sanitized JSON error payloads for unexpected server errors.
- **Remediation:** Added `unhandled_exception_handler` in `src/bondiq/main.py` that logs the exception server-side without request bodies and returns `{"detail": "Internal server error"}` with HTTP `500`.
- **Verification Method:** Added `test_unhandled_exception_returns_sanitized_500_without_stack_trace` in `tests/unit/test_security_and_reliability.py`.
- **Remaining Risk:** Low.

### F-03: `starlette==0.46.2` Advisories (`pip-audit`) — **RESOLVED**
- **Severity:** Medium (resolved)
- **Affected Component:** `pyproject.toml` / `uv.lock` (`fastapi==0.115.12` -> `starlette==0.46.2`)
- **Evidence:** Prior `uvx pip-audit` reported 14 entries representing 7 unique PYSEC advisories (`PYSEC-2026-1941`, `PYSEC-2026-1942`, `PYSEC-2026-161`, `PYSEC-2026-2281`, `PYSEC-2026-2280`, `PYSEC-2026-248`, `PYSEC-2026-249`) on `starlette==0.46.2`.
- **Remediation:** Executed a coordinated upgrade to `fastapi==0.135.4` and `starlette==1.3.1` in `pyproject.toml` and regenerated `uv.lock` via `uv lock --upgrade-package fastapi --upgrade-package starlette` (adding transitive `annotated-doc==0.0.7` and `typing-inspection==0.4.5`; no OpenTelemetry or unrelated upgrades).
- **Verification Method:** Fresh `uvx pip-audit` against `uv export --no-hashes --no-dev` returned **`No known vulnerabilities found`** (exit code `0`). Full `uv run pytest -q` passed (`219 passed`).
- **Remaining Risk:** None in the runtime dependency set. Separately, auditing the `dev` dependency group reported `pytest==8.3.5` (`PYSEC-2026-1845`, fixed in `9.0.3`); `pytest` is a dev-only test runner excluded from the production Docker image (`uv sync --frozen --no-dev`).

## 2. Security Controls Verified

| Area | Control | Status / Evidence |
|---|---|---|
| Secrets & `.env` | `.env` excluded in `.gitignore`; `.env.example` holds placeholders only; `postgres_password` uses `SecretStr` and non-empty validator in `config.py`; `safe_database_target` omits credentials from logs. | Verified |
| SQL Injection | All queries use SQLAlchemy 2 ORM / `select(...)` / `text("SELECT 1")` with parameterized binds; `URL.create(...)` avoids raw DSN string interpolation. | Verified |
| Input & Resource Limits | Pydantic v2 strict validation; `DEFAULT_MAX_BATCH_SIZE = 1000` on `/api/v1/pricing/batch`; `DEFAULT_MAX_SENSITIVITY_POINTS = 201` on `/api/v1/analytics/sensitivity`; non-finite `Decimal`/`float` rejected. | Verified |
| Database Immutability | 7 PostgreSQL `BEFORE UPDATE OR DELETE` triggers active on historical market-data, yield-curve, spread, and snapshot tables (`068499c9c43c`). | Verified |
| Container Hardening | `Dockerfile` uses `python:3.12.8-slim`, frozen `uv sync --frozen --no-dev --no-editable`, and runs as non-root `USER appuser`. | Verified |
| Transaction & Session Lifecycle | `get_db` in `dependencies.py` explicitly calls `session.rollback()` on exception and `session.close()` in `finally`. | Verified |
