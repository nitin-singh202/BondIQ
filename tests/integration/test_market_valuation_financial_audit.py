"""PostgreSQL integration audit tests for /api/v1/market-valuation/* error handling."""

import json
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

SAMPLE_DATASET_PATH = (
    Path(__file__).resolve().parents[2] / "data" / "us_treasury_synthetic_sample.json"
)


@pytest.mark.integration
def test_market_valuation_api_rejects_incompatible_spread_and_missing_inputs(
    integration_client: TestClient,
) -> None:
    sample = json.loads(SAMPLE_DATASET_PATH.read_text(encoding="utf-8"))
    sample["source"]["dataset_version"] = f"mv-audit-{uuid4().hex[:8]}"

    ing = integration_client.post(
        "/api/v1/market-data/observations",
        json={
            "source": sample["source"],
            "observations": sample["observations"],
            "reference_date": "2024-04-15",
        },
    ).json()
    obs_ids = [o["observation_id"] for o in ing]
    src_id = ing[0]["source_id"]

    curve = integration_client.post(
        "/api/v1/curves",
        json={
            "curve_name": f"UST-MVA-{uuid4().hex[:6]}",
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

    z_spread = integration_client.post(
        "/api/v1/credit-spreads",
        json={
            "issuer_or_bond_id": "MVA-CORP",
            "reference_curve_id": curve_id,
            "observation_date": "2024-04-15",
            "spread_bps": "90",
            "spread_type": "Z_SPREAD",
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
            "name": "MVA Bond 3Y",
            "currency": "USD",
            "face_value": "1000.00",
            "coupon_rate": "0.05",
            "coupon_frequency": "SEMIANNUAL",
            "issue_date": "2024-04-15",
            "maturity_date": "2027-04-15",
            "day_count_convention": "ACT/ACT_ICMA",
        },
    ).json()

    # Z_SPREAD on PAR_YIELD curve -> 422
    bad_z = integration_client.post(
        "/api/v1/market-valuation/value",
        json={
            "bond_id": bond["bond_id"],
            "settlement_date": "2024-04-15",
            "valuation_date": "2024-04-15",
            "snapshot_id": snap["snapshot_id"],
            "spread_id": z_spread["spread_id"],
            "market": "US",
        },
    )
    assert bad_z.status_code == 422

    # Valid valuation without Z_SPREAD returns INDICATIVE_PAR_YIELD_PROXY classification
    good_val = integration_client.post(
        "/api/v1/market-valuation/value",
        json={
            "bond_id": bond["bond_id"],
            "settlement_date": "2024-04-15",
            "valuation_date": "2024-04-15",
            "snapshot_id": snap["snapshot_id"],
            "market": "US",
        },
    )
    assert good_val.status_code == 200
    assert good_val.json()["valuation_classification"] == "INDICATIVE_PAR_YIELD_PROXY"

    # Missing snapshot -> 404
    missing_snap = integration_client.post(
        "/api/v1/market-valuation/replay",
        json={
            "bond_id": bond["bond_id"],
            "settlement_date": "2024-04-15",
            "valuation_date": "2024-04-15",
            "snapshot_id": str(uuid4()),
        },
    )
    assert missing_snap.status_code == 404
