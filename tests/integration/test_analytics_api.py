"""PostgreSQL integration tests for /api/v1/analytics/* and /api/v1/pricing/batch."""

from uuid import uuid4

import pytest
from fastapi.testclient import TestClient


def _create_test_bond(client: TestClient, name: str) -> str:
    resp = client.post(
        "/api/v1/bonds",
        json={
            "name": name,
            "currency": "USD",
            "face_value": "1000.00",
            "coupon_rate": "0.06",
            "coupon_frequency": "SEMIANNUAL",
            "issue_date": "2022-01-15",
            "maturity_date": "2027-01-15",
            "day_count_convention": "ACT/ACT_ICMA",
        },
    )
    assert resp.status_code == 201
    return str(resp.json()["bond_id"])


@pytest.mark.integration
def test_analytics_scenarios_and_sensitivity_endpoints(integration_client: TestClient) -> None:
    bond_id = _create_test_bond(integration_client, "M6 Scenario Bond")

    scen_resp = integration_client.post(
        "/api/v1/analytics/scenarios",
        json={
            "bond_id": bond_id,
            "settlement_date": "2024-06-10",
            "base_yield": "0.055",
        },
    )
    assert scen_resp.status_code == 200
    scen_data = scen_resp.json()
    assert scen_data["bond_id"] == bond_id
    assert len(scen_data["scenarios"]) == 9

    price_resp = integration_client.post(
        "/api/v1/pricing/price",
        json={"bond_id": bond_id, "settlement_date": "2024-06-10", "annual_yield": "0.055"},
    )
    assert price_resp.status_code == 200
    assert scen_data["base_dirty_price"] == price_resp.json()["dirty_price"]

    sens_resp = integration_client.post(
        "/api/v1/analytics/sensitivity",
        json={
            "bond_id": bond_id,
            "settlement_date": "2024-06-10",
            "base_yield": "0.055",
            "min_shift_bps": "-100",
            "max_shift_bps": "100",
            "step_bps": "50",
        },
    )
    assert sens_resp.status_code == 200
    sens_data = sens_resp.json()
    assert len(sens_data["points"]) == 5


@pytest.mark.integration
def test_batch_pricing_endpoint_mixed_outcomes(integration_client: TestClient) -> None:
    bond_id = _create_test_bond(integration_client, "M6 Batch Bond")
    missing_id = str(uuid4())

    batch_resp = integration_client.post(
        "/api/v1/pricing/batch",
        json={
            "use_cache": True,
            "items": [
                {
                    "item_id": "ok-1",
                    "bond_id": bond_id,
                    "settlement_date": "2024-06-10",
                    "annual_yield": "0.05",
                    "include_risk_metrics": True,
                },
                {
                    "item_id": "missing-bond",
                    "bond_id": missing_id,
                    "settlement_date": "2024-06-10",
                    "annual_yield": "0.05",
                },
                {
                    "item_id": "bad-settle",
                    "bond_id": bond_id,
                    "settlement_date": "2030-01-01",
                    "annual_yield": "0.05",
                },
            ],
        },
    )
    assert batch_resp.status_code == 200
    data = batch_resp.json()
    assert data["total_items"] == 3
    assert data["succeeded_count"] == 1
    assert data["failed_count"] == 2
    assert [item["item_id"] for item in data["items"]] == ["ok-1", "missing-bond", "bad-settle"]
    assert data["items"][0]["status"] == "success"
    assert data["items"][0]["risk"] is not None
    assert data["items"][1]["status"] == "error"
    assert data["items"][1]["error_code"] == "BondNotFound"
    assert data["items"][2]["status"] == "error"


@pytest.mark.integration
def test_analytics_api_limits_and_error_codes(integration_client: TestClient) -> None:
    bond_id = _create_test_bond(integration_client, "M6 Limits Bond")
    missing_id = str(uuid4())

    # 404 on unknown bond
    assert (
        integration_client.post(
            "/api/v1/analytics/scenarios",
            json={"bond_id": missing_id, "settlement_date": "2024-06-10", "base_yield": "0.05"},
        ).status_code
        == 404
    )
    assert (
        integration_client.post(
            "/api/v1/analytics/sensitivity",
            json={"bond_id": missing_id, "settlement_date": "2024-06-10", "base_yield": "0.05"},
        ).status_code
        == 404
    )

    # 422 on sensitivity > 201 points
    over_sens = integration_client.post(
        "/api/v1/analytics/sensitivity",
        json={
            "bond_id": bond_id,
            "settlement_date": "2024-06-10",
            "base_yield": "0.05",
            "min_shift_bps": "-101",
            "max_shift_bps": "100",
            "step_bps": "1",
        },
    )
    assert over_sens.status_code == 422

    # 422 on empty batch and oversized batch (> 1000)
    assert (
        integration_client.post(
            "/api/v1/pricing/batch",
            json={"items": []},
        ).status_code
        == 422
    )
    oversized = [
        {
            "item_id": f"i-{idx}",
            "bond_id": bond_id,
            "settlement_date": "2024-06-10",
            "annual_yield": "0.05",
        }
        for idx in range(1001)
    ]
    assert (
        integration_client.post(
            "/api/v1/pricing/batch",
            json={"items": oversized},
        ).status_code
        == 422
    )
