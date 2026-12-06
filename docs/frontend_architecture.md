# BondIQ Frontend Architecture & Setup Guide

## 1. Overview

The BondIQ frontend (`frontend/`) is a React 19 + TypeScript + Vite + Tailwind CSS v4 institutional fixed-income analytics application connected directly to the FastAPI backend (`http://127.0.0.1:8001` via Vite dev proxy `/api` and `/health`).

All financial calculations, YTM root-finding, risk metrics, curve interpolations, and scenario repricing originate exclusively from the Python backend.

## 2. Setup & Running Locally

### Prerequisites
- Node.js `>= 20` (tested on `v24.11.1`) and `npm` (`11.6.2`)
- Running BondIQ backend + PostgreSQL (`docker compose up -d` on port `8001`)

### Environment Configuration
Copy `frontend/.env.example` to `frontend/.env`:
```env
VITE_API_BASE_URL=
VITE_API_PROXY_TARGET=http://127.0.0.1:8001
```

### Commands
```bash
cd frontend
npm install
npm run dev      # http://127.0.0.1:5173 (proxies /api & /health -> 127.0.0.1:8001)
npm test         # Vitest + Testing Library unit/integration tests
npm run build    # TypeScript check (tsc -b) + Vite production bundle
```

## 3. Pages & Backend Integration Matrix

| Page | Route | Backend Endpoints Consumed |
|---|---|---|
| Executive Overview | `/` | `GET /health/ready`, `GET /api/v1/curves`, `GET /api/v1/market-data/observations`, `GET /api/v1/market-data/sources`, `GET /api/v1/credit-spreads` |
| Bond Pricing Terminal | `/pricing` | `POST /api/v1/bonds`, `GET /api/v1/bonds/{id}`, `GET /api/v1/bonds/{id}/cashflows`, `GET /api/v1/bonds/{id}/schedule`, `POST /api/v1/pricing/price`, `POST /api/v1/pricing/ytm` |
| Risk & Scenario Laboratory | `/risk` | `POST /api/v1/pricing/risk`, `POST /api/v1/analytics/scenarios`, `POST /api/v1/analytics/sensitivity` |
| Market Intelligence | `/market` | `GET /api/v1/curves`, `GET /api/v1/curves/{id}/interpolate`, `GET /api/v1/market-data/observations`, `GET /api/v1/credit-spreads`, `POST /api/v1/market-data/snapshots`, `GET /api/v1/market-data/snapshots/{id}`, `POST /api/v1/market-valuation/{resolve-yield,value,replay,compare}` |
| Batch Valuation Workspace | `/batch` | `POST /api/v1/pricing/batch` |
| Valuation History | `/history` | Session audit log of executed `/value` and `/replay` responses with replay links |

## 4. Proposed Backend Additions (Not Implemented)
- `GET /api/v1/bonds` (paginated list) to browse all persisted bonds without pasting UUIDs across browser sessions.
- `GET /api/v1/market-data/snapshots` (paginated list) to browse all historical snapshots.
- `GET /api/v1/market-valuation/history` (persisted valuation log) for cross-session server-side valuation history.
