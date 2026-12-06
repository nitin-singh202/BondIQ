"""PostgreSQL integration tests for exact historical valuation replay reproducibility."""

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
def test_historical_valuation_replay_is_bit_for_bit_reproducible(
    integration_client: TestClient,
) -> None:
    sample = json.loads(SAMPLE_DATASET_PATH.read_text(encoding="utf-8"))
    sample["source"]["dataset_version"] = f"replay-v1-{uuid4().hex[:8]}"

    ing1 = integration_client.post(
        "/api/v1/market-data/observations",
        json={
            "source": sample["source"],
            "observations": sample["observations"],
            "reference_date": "2024-04-15",
        },
    ).json()
    obs1_ids = [o["observation_id"] for o in ing1]
    src1_id = ing1[0]["source_id"]

    curve_name = f"UST-REPLAY-{uuid4().hex[:6]}"
    c1 = integration_client.post(
        "/api/v1/curves",
        json={
            "curve_name": curve_name,
            "curve_version": 1,
            "currency": "USD",
            "market": "US",
            "curve_type": "TREASURY_REFERENCE",
            "yield_semantics": "PAR_YIELD",
            "valuation_date": "2024-04-15",
            "source_id": src1_id,
            "observation_ids": obs1_ids,
            "construction_method": "DIRECT_PAR_NODES",
            "compounding_convention": "SEMIANNUAL",
            "day_count_convention": "ACT/ACT_ICMA",
        },
    ).json()
    snap1 = integration_client.post(
        "/api/v1/market-data/snapshots",
        json={
            "valuation_date": "2024-04-15",
            "curve_ids": [c1["curve_id"]],
            "observation_ids": obs1_ids,
        },
    ).json()

    spread1 = integration_client.post(
        "/api/v1/credit-spreads",
        json={
            "issuer_or_bond_id": "REPLAY-CORP",
            "reference_curve_id": c1["curve_id"],
            "observation_date": "2024-04-15",
            "spread_bps": "80",
            "spread_type": "G_SPREAD",
            "currency": "USD",
            "source_id": src1_id,
            "data_timestamp": "2024-04-15T16:00:00Z",
        },
    ).json()

    bond = integration_client.post(
        "/api/v1/bonds",
        json={
            "name": "Replay Bond 3Y",
            "currency": "USD",
            "face_value": "1000.00",
            "coupon_rate": "0.05",
            "coupon_frequency": "SEMIANNUAL",
            "issue_date": "2024-04-15",
            "maturity_date": "2027-04-15",
            "day_count_convention": "ACT/ACT_ICMA",
        },
    ).json()

    replay_req1 = {
        "bond_id": bond["bond_id"],
        "settlement_date": "2024-04-15",
        "valuation_date": "2024-04-15",
        "snapshot_id": snap1["snapshot_id"],
        "spread_id": spread1["spread_id"],
        "market": "US",
    }
    val1 = integration_client.post("/api/v1/market-valuation/replay", json=replay_req1)
    assert val1.status_code == 200
    val1_json = val1.json()

    # Ingest newer observations (+100 bps) & create curve version 2 + snapshot 2
    sample["source"]["dataset_version"] = f"replay-v2-{uuid4().hex[:8]}"
    for o in sample["observations"]:
        o["observed_value"] = str(Decimal(o["observed_value"]) + Decimal("1.00"))
    ing2 = integration_client.post(
        "/api/v1/market-data/observations",
        json={
            "source": sample["source"],
            "observations": sample["observations"],
            "reference_date": "2024-04-15",
        },
    ).json()
    obs2_ids = [o["observation_id"] for o in ing2]
    src2_id = ing2[0]["source_id"]
    c2 = integration_client.post(
        "/api/v1/curves",
        json={
            "curve_name": curve_name,
            "curve_version": 2,
            "currency": "USD",
            "market": "US",
            "curve_type": "TREASURY_REFERENCE",
            "yield_semantics": "PAR_YIELD",
            "valuation_date": "2024-04-15",
            "source_id": src2_id,
            "observation_ids": obs2_ids,
            "construction_method": "DIRECT_PAR_NODES",
            "compounding_convention": "SEMIANNUAL",
            "day_count_convention": "ACT/ACT_ICMA",
        },
    ).json()
    snap2 = integration_client.post(
        "/api/v1/market-data/snapshots",
        json={
            "valuation_date": "2024-04-15",
            "curve_ids": [c2["curve_id"]],
            "observation_ids": obs2_ids,
        },
    ).json()

    # Replay snapshot 1 again -> must return identical Decimal values!
    replayed1 = integration_client.post("/api/v1/market-valuation/replay", json=replay_req1)
    assert replayed1.status_code == 200
    assert replayed1.json() == val1_json

    # Snapshot 2 produces a lower clean price (higher yield)
    val2 = integration_client.post(
        "/api/v1/market-valuation/replay",
        json={
            "bond_id": bond["bond_id"],
            "settlement_date": "2024-04-15",
            "valuation_date": "2024-04-15",
            "snapshot_id": snap2["snapshot_id"],
            "market": "US",
        },
    )
    assert val2.status_code == 200
    assert Decimal(val2.json()["pricing_yield"]) != Decimal(val1_json["pricing_yield"])
