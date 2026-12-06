"""PostgreSQL integration tests for Bond API endpoints."""

from uuid import uuid4

import pytest
from fastapi.testclient import TestClient


@pytest.mark.integration
def test_bond_api_create_get_schedule_and_cashflows(integration_client: TestClient) -> None:
    isin = f"US{uuid4().hex[:9].upper()}1"
    payload = {
        "isin": isin,
        "name": "API Integration Bond 5.0%",
        "currency": "USD",
        "face_value": "1000.00",
        "coupon_rate": "0.05",
        "coupon_frequency": "SEMIANNUAL",
        "issue_date": "2024-01-15",
        "maturity_date": "2026-01-15",
        "day_count_convention": "THIRTY_360_US" if False else "30/360_US",
        "business_day_convention": "UNADJUSTED",
        "end_of_month_rule": False,
        "schedule_generation_rule": "BACKWARD",
        "stub_policy": "SHORT",
    }

    create_resp = integration_client.post("/api/v1/bonds", json=payload)
    assert create_resp.status_code == 201
    created = create_resp.json()
    bond_id = created["bond_id"]
    assert created["isin"] == isin
    assert created["currency"] == "USD"

    get_resp = integration_client.get(f"/api/v1/bonds/{bond_id}")
    assert get_resp.status_code == 200
    assert get_resp.json()["bond_id"] == bond_id

    sched_resp = integration_client.get(f"/api/v1/bonds/{bond_id}/schedule")
    assert sched_resp.status_code == 200
    sched = sched_resp.json()
    assert len(sched["periods"]) == 4
    assert sched["dates_unadjusted"] is True
    assert sched["periods"][-1]["accrual_end"] == "2026-01-15"

    cf_resp = integration_client.get(f"/api/v1/bonds/{bond_id}/cashflows")
    assert cf_resp.status_code == 200
    cfs = cf_resp.json()["cash_flows"]
    assert len(cfs) == 4
    assert cfs[0]["coupon_amount"] == "25.00"
    assert cfs[-1]["principal_amount"] == "1000.00"
    assert cfs[-1]["total_amount"] == "1025.00"

    # Duplicate ISIN returns 409
    dup_resp = integration_client.post("/api/v1/bonds", json=payload)
    assert dup_resp.status_code == 409

    # Missing bond returns 404
    missing_resp = integration_client.get(f"/api/v1/bonds/{uuid4()}")
    assert missing_resp.status_code == 404


@pytest.mark.integration
def test_bond_api_rejects_invalid_terms(integration_client: TestClient) -> None:
    bad_payload = {
        "name": "Invalid Bond",
        "currency": "USD",
        "face_value": "-100",
        "coupon_rate": "0.05",
        "coupon_frequency": "ANNUAL",
        "issue_date": "2026-01-15",
        "maturity_date": "2024-01-15",
        "day_count_convention": "ACT/360",
    }
    resp = integration_client.post("/api/v1/bonds", json=bad_payload)
    assert resp.status_code == 422
