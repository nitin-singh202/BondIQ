"""End-to-end PostgreSQL integration tests for Milestone 4 Market Data & Yield Curve API."""

import json
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

SAMPLE_DATASET_PATH = (
    Path(__file__).resolve().parents[2] / "data" / "us_treasury_synthetic_sample.json"
)


@pytest.mark.integration
def test_end_to_end_market_data_curve_snapshot_and_pricing_workflow(
    integration_client: TestClient,
) -> None:
    sample = json.loads(SAMPLE_DATASET_PATH.read_text(encoding="utf-8"))
    unique_ver = f"{sample['source']['dataset_version']}-{uuid4().hex[:8]}"
    sample["source"]["dataset_version"] = unique_ver

    # 1. Ingest observations from committed synthetic sample dataset
    ingest_resp = integration_client.post(
        "/api/v1/market-data/observations",
        json={
            "source": sample["source"],
            "observations": sample["observations"],
            "reference_date": "2024-04-15",
        },
    )
    assert ingest_resp.status_code == 201
    obs_list = ingest_resp.json()
    assert len(obs_list) == 5
    source_id = obs_list[0]["source_id"]
    obs_ids = [o["observation_id"] for o in obs_list]

    # Duplicate ingestion rejected with 409; skip_duplicates=True succeeds idempotently
    dup_resp = integration_client.post(
        "/api/v1/market-data/observations",
        json={"source": sample["source"], "observations": sample["observations"]},
    )
    assert dup_resp.status_code == 409

    idemp_resp = integration_client.post(
        "/api/v1/market-data/observations",
        json={
            "source": sample["source"],
            "observations": sample["observations"],
            "skip_duplicates": True,
        },
    )
    assert idemp_resp.status_code == 201
    assert [o["observation_id"] for o in idemp_resp.json()] == obs_ids

    # 2. Construct immutable par-yield curve
    curve_name = f"UST-SYN-PAR-{uuid4().hex[:6]}"
    curve_resp = integration_client.post(
        "/api/v1/curves",
        json={
            "curve_name": curve_name,
            "curve_version": 1,
            "currency": "USD",
            "market": "US",
            "curve_type": "TREASURY_REFERENCE",
            "yield_semantics": "PAR_YIELD",
            "valuation_date": "2024-04-15",
            "source_id": source_id,
            "observation_ids": obs_ids,
            "construction_method": "DIRECT_PAR_NODES",
            "compounding_convention": "SEMIANNUAL",
            "day_count_convention": "ACT/ACT_ICMA",
        },
    )
    assert curve_resp.status_code == 201
    curve = curve_resp.json()
    curve_id = curve["curve_id"]
    assert len(curve["nodes"]) == 5

    # 3. Interpolate yield at 3.5Y (between 2Y=0.0492 and 5Y=0.0465 -> 0.04785)
    interp_resp = integration_client.get(
        f"/api/v1/curves/{curve_id}/interpolate",
        params={"tenor_years": "3.5"},
    )
    assert interp_resp.status_code == 200
    assert Decimal(interp_resp.json()["yield_decimal"]) == Decimal("0.04785")

    # Extrapolation rejected without allow_extrapolation=true
    extrap_err = integration_client.get(
        f"/api/v1/curves/{curve_id}/interpolate",
        params={"tenor_years": "15"},
    )
    assert extrap_err.status_code == 422

    # 4. Create credit spread (100 bps = 0.0100)
    spread_resp = integration_client.post(
        "/api/v1/credit-spreads",
        json={
            "issuer_or_bond_id": "SYN-CORP-3.5Y",
            "reference_curve_id": curve_id,
            "observation_date": "2024-04-15",
            "spread_bps": "100",
            "spread_type": "G_SPREAD",
            "currency": "USD",
            "source_id": source_id,
            "data_timestamp": "2024-04-15T16:00:00Z",
        },
    )
    assert spread_resp.status_code == 201
    assert spread_resp.json()["spread_decimal"] == "0.01000000"

    # 5. Create immutable snapshot
    snap_resp = integration_client.post(
        "/api/v1/market-data/snapshots",
        json={
            "valuation_date": "2024-04-15",
            "curve_ids": [curve_id],
            "observation_ids": obs_ids,
        },
    )
    assert snap_resp.status_code == 201
    snap_id = snap_resp.json()["snapshot_id"]
    assert snap_resp.json()["quality_summary"] == {"VALID": 5}

    get_snap = integration_client.get(f"/api/v1/market-data/snapshots/{snap_id}")
    assert get_snap.status_code == 200
    assert get_snap.json()["curve_ids"] == [curve_id]
