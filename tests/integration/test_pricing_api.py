"""PostgreSQL integration tests for /api/v1/pricing endpoints."""

from uuid import uuid4

import pytest
from fastapi.testclient import TestClient


@pytest.mark.integration
def test_pricing_api_price_ytm_risk_and_analytics(integration_client: TestClient) -> None:
    create_resp = integration_client.post(
        "/api/v1/bonds",
        json={
            "name": "Pricing API Integration Bond",
            "currency": "USD",
            "face_value": "1000.00",
            "coupon_rate": "0.05",
            "coupon_frequency": "SEMIANNUAL",
            "issue_date": "2024-01-15",
            "maturity_date": "2026-01-15",
            "day_count_convention": "ACT/ACT_ICMA",
        },
    )
    assert create_resp.status_code == 201
    bond_id = create_resp.json()["bond_id"]

    price_resp = integration_client.post(
        "/api/v1/pricing/price",
        json={"bond_id": bond_id, "settlement_date": "2024-04-15", "annual_yield": "0.05"},
    )
    assert price_resp.status_code == 200
    price_data = price_resp.json()
    assert price_data["bond_id"] == bond_id
    assert price_data["currency"] == "USD"

    ytm_resp = integration_client.post(
        "/api/v1/pricing/ytm",
        json={
            "bond_id": bond_id,
            "settlement_date": "2024-04-15",
            "dirty_price": price_data["dirty_price"],
        },
    )
    assert ytm_resp.status_code == 200
    ytm_data = ytm_resp.json()
    assert ytm_data["converged"] is True
    assert abs(float(ytm_data["annual_ytm"]) - 0.05) < 1e-3

    risk_resp = integration_client.post(
        "/api/v1/pricing/risk",
        json={"bond_id": bond_id, "settlement_date": "2024-04-15", "annual_yield": "0.05"},
    )
    assert risk_resp.status_code == 200
    assert float(risk_resp.json()["macaulay_duration"]) > 0
    assert float(risk_resp.json()["dv01"]) > 0

    analytics_resp = integration_client.post(
        "/api/v1/pricing/analytics",
        json={"bond_id": bond_id, "settlement_date": "2024-04-15", "annual_yield": "0.05"},
    )
    assert analytics_resp.status_code == 200
    assert "price" in analytics_resp.json() and "risk" in analytics_resp.json()

    # Unknown bond -> 404
    missing_resp = integration_client.post(
        "/api/v1/pricing/price",
        json={"bond_id": str(uuid4()), "settlement_date": "2024-04-15", "annual_yield": "0.05"},
    )
    assert missing_resp.status_code == 404

    # Invalid settlement -> 422
    bad_settle = integration_client.post(
        "/api/v1/pricing/price",
        json={"bond_id": bond_id, "settlement_date": "2026-01-15", "annual_yield": "0.05"},
    )
    assert bad_settle.status_code == 422
