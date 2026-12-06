"""PostgreSQL integration tests for database-level immutability and historical snapshots."""

import json
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from bondiq.config import Settings
from bondiq.database import create_db_engine, create_session_factory

SAMPLE_DATASET_PATH = (
    Path(__file__).resolve().parents[2] / "data" / "us_treasury_synthetic_sample.json"
)


def _assert_direct_sql_blocked(session, sql: str, params: dict[str, object]) -> None:
    """Execute direct SQL UPDATE/DELETE and assert PostgreSQL trigger rejects it."""
    with pytest.raises(IntegrityError, match="Immutable historical table"):
        session.execute(text(sql), params)
        session.flush()
    session.rollback()


@pytest.mark.integration
def test_historical_snapshot_remains_immutable_after_newer_ingestion_and_curve_versions(
    integration_client: TestClient,
) -> None:
    sample = json.loads(SAMPLE_DATASET_PATH.read_text(encoding="utf-8"))
    ver1 = f"audit-v1-{uuid4().hex[:8]}"
    sample["source"]["dataset_version"] = ver1

    ing1 = integration_client.post(
        "/api/v1/market-data/observations",
        json={
            "source": sample["source"],
            "observations": sample["observations"],
            "reference_date": "2024-04-15",
        },
    )
    assert ing1.status_code == 201
    obs1_ids = [o["observation_id"] for o in ing1.json()]
    src1_id = ing1.json()[0]["source_id"]

    curve_name = f"UST-AUDIT-{uuid4().hex[:6]}"
    c1_resp = integration_client.post(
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
    )
    assert c1_resp.status_code == 201
    c1_id = c1_resp.json()["curve_id"]
    c1_nodes_before = c1_resp.json()["nodes"]

    snap_resp = integration_client.post(
        "/api/v1/market-data/snapshots",
        json={
            "valuation_date": "2024-04-15",
            "curve_ids": [c1_id],
            "observation_ids": obs1_ids,
        },
    )
    assert snap_resp.status_code == 201
    snap_before = snap_resp.json()
    snap_id = snap_before["snapshot_id"]

    # Ingest newer dataset version and create curve_version=2
    ver2 = f"audit-v2-{uuid4().hex[:8]}"
    sample["source"]["dataset_version"] = ver2
    for obs in sample["observations"]:
        obs["observed_value"] = "5.50"

    ing2 = integration_client.post(
        "/api/v1/market-data/observations",
        json={
            "source": sample["source"],
            "observations": sample["observations"],
            "reference_date": "2024-04-15",
        },
    )
    assert ing2.status_code == 201
    obs2_ids = [o["observation_id"] for o in ing2.json()]
    src2_id = ing2.json()[0]["source_id"]

    c2_resp = integration_client.post(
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
    )
    assert c2_resp.status_code == 201
    c2_id = c2_resp.json()["curve_id"]
    assert c2_id != c1_id

    # Retrieve original snapshot and both curve versions -> v1 unchanged, v2 distinct
    snap_after = integration_client.get(f"/api/v1/market-data/snapshots/{snap_id}").json()
    assert snap_after == snap_before
    c1_nodes_after = integration_client.get(f"/api/v1/curves/{c1_id}/nodes").json()
    assert c1_nodes_after == c1_nodes_before
    c2_nodes = integration_client.get(f"/api/v1/curves/{c2_id}/nodes").json()
    assert c2_nodes[0]["yield_decimal"] == "0.05500000"


@pytest.mark.integration
def test_direct_sql_update_and_delete_blocked_by_postgresql_triggers(
    integration_client: TestClient,
    integration_settings: Settings,
) -> None:
    """Bypass repositories and verify PostgreSQL triggers block UPDATE/DELETE on all 7 tables."""
    sample = json.loads(SAMPLE_DATASET_PATH.read_text(encoding="utf-8"))
    sample["source"]["dataset_version"] = f"sql-trig-{uuid4().hex[:8]}"

    ing = integration_client.post(
        "/api/v1/market-data/observations",
        json={
            "source": sample["source"],
            "observations": sample["observations"],
            "reference_date": "2024-04-15",
        },
    )
    assert ing.status_code == 201
    obs_id = UUID(ing.json()[0]["observation_id"])
    obs_ids = [o["observation_id"] for o in ing.json()]
    src_id = ing.json()[0]["source_id"]

    curve = integration_client.post(
        "/api/v1/curves",
        json={
            "curve_name": f"UST-SQL-{uuid4().hex[:6]}",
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
    )
    assert curve.status_code == 201
    curve_id = UUID(curve.json()["curve_id"])

    spread = integration_client.post(
        "/api/v1/credit-spreads",
        json={
            "issuer_or_bond_id": "SQL-TRIG-CORP",
            "reference_curve_id": str(curve_id),
            "observation_date": "2024-04-15",
            "spread_bps": "75",
            "spread_type": "G_SPREAD",
            "currency": "USD",
            "source_id": src_id,
            "data_timestamp": "2024-04-15T16:00:00Z",
        },
    )
    assert spread.status_code == 201
    spread_id = UUID(spread.json()["spread_id"])

    snap = integration_client.post(
        "/api/v1/market-data/snapshots",
        json={
            "valuation_date": "2024-04-15",
            "curve_ids": [str(curve_id)],
            "observation_ids": obs_ids,
        },
    )
    assert snap.status_code == 201
    snap_id = UUID(snap.json()["snapshot_id"])

    engine = create_db_engine(integration_settings)
    session_factory = create_session_factory(engine)
    session = session_factory()
    try:
        # A. market_data_observations
        _assert_direct_sql_blocked(
            session,
            "UPDATE market_data_observations SET normalized_decimal_value = 0.099 WHERE id = :id",
            {"id": obs_id},
        )
        _assert_direct_sql_blocked(
            session,
            "DELETE FROM market_data_observations WHERE id = :id",
            {"id": obs_id},
        )

        # B. yield_curve_nodes & yield_curves
        _assert_direct_sql_blocked(
            session,
            "UPDATE yield_curve_nodes SET yield_decimal = 0.099 WHERE curve_id = :id",
            {"id": curve_id},
        )
        _assert_direct_sql_blocked(
            session,
            "DELETE FROM yield_curve_nodes WHERE curve_id = :id",
            {"id": curve_id},
        )
        _assert_direct_sql_blocked(
            session,
            "UPDATE yield_curves SET curve_name = 'MUTATED' WHERE id = :id",
            {"id": curve_id},
        )
        _assert_direct_sql_blocked(
            session,
            "DELETE FROM yield_curves WHERE id = :id",
            {"id": curve_id},
        )

        # C. market_data_snapshots, snapshot_curve_links, snapshot_observation_links
        _assert_direct_sql_blocked(
            session,
            "UPDATE market_data_snapshots SET valuation_date = '2025-01-01' WHERE id = :id",
            {"id": snap_id},
        )
        _assert_direct_sql_blocked(
            session,
            "DELETE FROM market_data_snapshots WHERE id = :id",
            {"id": snap_id},
        )
        _assert_direct_sql_blocked(
            session,
            "UPDATE snapshot_curve_links SET curve_id = :cid WHERE snapshot_id = :sid",
            {"cid": curve_id, "sid": snap_id},
        )
        _assert_direct_sql_blocked(
            session,
            "DELETE FROM snapshot_curve_links WHERE snapshot_id = :sid",
            {"sid": snap_id},
        )
        _assert_direct_sql_blocked(
            session,
            "UPDATE snapshot_observation_links SET observation_id = :oid WHERE snapshot_id = :sid",
            {"oid": obs_id, "sid": snap_id},
        )
        _assert_direct_sql_blocked(
            session,
            "DELETE FROM snapshot_observation_links WHERE snapshot_id = :sid",
            {"sid": snap_id},
        )

        # D. credit_spread_observations
        _assert_direct_sql_blocked(
            session,
            "UPDATE credit_spread_observations SET spread_bps = 999 WHERE id = :id",
            {"id": spread_id},
        )
        _assert_direct_sql_blocked(
            session,
            "DELETE FROM credit_spread_observations WHERE id = :id",
            {"id": spread_id},
        )
    finally:
        session.close()
        engine.dispose()
