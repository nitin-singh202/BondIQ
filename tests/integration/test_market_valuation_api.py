"""PostgreSQL integration tests for /api/v1/market-valuation/* endpoints."""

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
def test_market_valuation_api_resolve_value_and_compare(
    integration_client: TestClient,
) -> None:
    sample = json.loads(SAMPLE_DATASET_PATH.read_text(encoding="utf-8"))
    sample["source"]["dataset_version"] = f"mv-api-{uuid4().hex[:8]}"

    ing = integration_client.post(
        "/api/v1/market-data/observations",
        json={
            "source": sample["source"],
            "observations": sample["observations"],
            "reference_date": "2024-04-15",
        },
    )
    assert ing.status_code == 201
    obs_ids = [o["observation_id"] for o in ing.json()]
    src_id = ing.json()[0]["source_id"]

    curve = integration_client.post(
        "/api/v1/curves",
        json={
            "curve_name": f"UST-MV-{uuid4().hex[:6]}",
            "curve_version": 1,
            "currency": "USD",
            "market": "US",
            "curve_type": "TREASURY_REFERENCE",
            "yield_semantics": "PAR_YIELD",
            "valuation_date": "2024-04-15",
            "source_id": src_id,
            "observation_ids": obs_ids,
            "construction_method": "DIRECT_PAR_NODES",
            "compounding_convention": "SEMIANNUAL",
            "day_count_convention": "ACT/ACT_ICMA",
        },
    ).json()
    curve_id = curve["curve_id"]

    spread = integration_client.post(
        "/api/v1/credit-spreads",
        json={
            "issuer_or_bond_id": "MV-CORP-3Y",
            "reference_curve_id": curve_id,
            "observation_date": "2024-04-15",
            "spread_bps": "100",
            "spread_type": "G_SPREAD",
            "currency": "USD",
            "source_id": src_id,
            "data_timestamp": "2024-04-15T16:00:00Z",
        },
    ).json()

    snap = integration_client.post(
        "/api/v1/market-data/snapshots",
        json={
            "valuation_date": "2024-04-15",
            "curve_ids": [curve_id],
            "observation_ids": obs_ids,
        },
    ).json()

    bond = integration_client.post(
        "/api/v1/bonds",
        json={
            "name": "MV API Bond 3Y",
            "currency": "USD",
            "face_value": "1000.00",
            "coupon_rate": "0.05",
            "coupon_frequency": "SEMIANNUAL",
            "issue_date": "2024-04-15",
            "maturity_date": "2027-04-15",
            "day_count_convention": "ACT/ACT_ICMA",
        },
    ).json()
    bond_id = bond["bond_id"]

    req_body = {
        "bond_id": bond_id,
        "settlement_date": "2024-04-15",
        "valuation_date": "2024-04-15",
        "snapshot_id": snap["snapshot_id"],
        "spread_id": spread["spread_id"],
        "expected_spread_type": "G_SPREAD",
        "market": "US",
    }

    res_y = integration_client.post("/api/v1/market-valuation/resolve-yield", json=req_body)
    assert res_y.status_code == 200
    assert Decimal(res_y.json()["spread_decimal"]) == Decimal("0.01")

    val_resp = integration_client.post("/api/v1/market-valuation/value", json=req_body)
    assert val_resp.status_code == 200
    val_data = val_resp.json()
    assert Decimal(val_data["dirty_price"]) == (
        Decimal(val_data["clean_price"]) + Decimal(val_data["accrued_interest"])
    )
    assert Decimal(val_data["macaulay_duration"]) > Decimal("0")
    assert Decimal(val_data["dv01"]) > Decimal("0")

    cmp_resp = integration_client.post(
        "/api/v1/market-valuation/compare",
        json={**req_body, "observed_price": "990.00", "observed_currency": "USD"},
    )
    assert cmp_resp.status_code == 200
    assert Decimal(cmp_resp.json()["price_difference"]) == (
        Decimal(val_data["clean_price"]) - Decimal("990.00")
    )
