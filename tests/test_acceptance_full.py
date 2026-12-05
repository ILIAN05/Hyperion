"""Full SQLAlchemy + SQLite + FastAPI Acceptance Test Suite (Tests 001 through 010, Section 16).

Executes end-to-end persistence, import, provenance, source independence, contradiction,
temporal reasoning, human review audit, cross-view API consistency, and deterministic
reproducibility tests against an isolated file-backed SQLite database.
"""

from __future__ import annotations

from pathlib import Path

import pytest

sqlalchemy = pytest.importorskip("sqlalchemy")
pytest.importorskip("httpx")

from fastapi.testclient import TestClient

from backend.app.core.database import configure_database, get_session_factory
from backend.app.data_fusion.pipeline import seed_synthetic_demonstration
from backend.app.main import create_app

REPO_ROOT = Path(__file__).resolve().parents[1]
SYNTHETIC_DIR = REPO_ROOT / "data" / "synthetic"


@pytest.fixture()
def seeded_client(tmp_path: Path) -> tuple[TestClient, Path]:
    db_file = tmp_path / "test_ife_acceptance.db"
    db_url = f"sqlite:///{db_file.as_posix()}"
    configure_database(db_url)
    session = get_session_factory()()
    try:
        seed_synthetic_demonstration(session, reset_first=True)
    finally:
        session.close()

    app = create_app()
    return TestClient(app), db_file


def test_001_persistence_across_restart(seeded_client: tuple[TestClient, Path]) -> None:
    """Test 001 — Entities, observations, claims and reviews remain available after restart."""
    client, db_file = seeded_client

    rev_resp = client.post(
        "/api/reviews",
        json={
            "claim_id": "CLM-BRG001-OPEN",
            "new_status": "WITHDRAWN",
            "actor": "qa.tester",
            "reason": "Confirmed barrier locked across carriageway at 09:22 UTC.",
        },
    )
    assert rev_resp.status_code == 201

    # Simulate application restart by disposing and re-creating SQLAlchemy engine & FastAPI app
    configure_database(f"sqlite:///{db_file.as_posix()}")
    restarted_client = TestClient(create_app())

    dash = restarted_client.get("/api/dashboard").json()
    assert dash["totals"]["entities"] == 25
    assert dash["totals"]["observations"] >= 48
    assert dash["totals"]["reviews"] >= 2

    claim_after = restarted_client.get("/api/claims/CLM-BRG001-OPEN").json()
    assert claim_after["verification_status"] == "WITHDRAWN"
    assert len(claim_after["review_history"]) == 1


def test_002_import_validation_and_duplicate_guard(
    seeded_client: tuple[TestClient, Path]
) -> None:
    """Test 002 — Synthetic records import cleanly, invalid rows reported, duplicates skipped."""
    client, _ = seeded_client

    csv_payload = (
        "id,entity_ref,observed_at,observed_property,observed_value,unit\n"
        "OBS-T002,ENT-SEN-001,2026-11-14T11:58:00Z,water_level_cm,421,cm\n"
    )
    r1 = client.post(
        "/api/import/raw",
        json={
            "format_name": "csv",
            "content": csv_payload,
            "source_name": "Test 002 Telemetry Batch",
            "source_type": "SENSOR_TELEMETRY",
            "original_reference": "test://batch-002",
        },
    )
    assert r1.status_code == 200
    body1 = r1.json()
    assert body1["status"] == "IMPORTED"
    assert body1["observations_created"] == 1

    # Repeated import of identical content must be prevented by SHA-256 duplicate guard
    r2 = client.post(
        "/api/import/raw",
        json={
            "format_name": "csv",
            "content": csv_payload,
            "source_name": "Test 002 Telemetry Batch Duplicate",
            "source_type": "SENSOR_TELEMETRY",
            "original_reference": "test://batch-002-dup",
        },
    )
    assert r2.status_code == 200
    assert r2.json()["status"] == "DUPLICATE_SKIPPED"
    assert r2.json()["duplicate_detected"] is True

    # Mixed invalid/valid CSV must report explicit validation errors
    mixed_bad = (SYNTHETIC_DIR / "invalid_samples_test.csv").read_text(encoding="utf-8")
    r3 = client.post(
        "/api/import/raw",
        json={
            "format_name": "csv",
            "content": mixed_bad,
            "source_name": "Invalid Sample Verification Batch",
            "source_type": "PUBLIC_REPORT",
            "original_reference": "test://invalid-samples",
        },
    )
    assert r3.status_code == 200
    body3 = r3.json()
    assert body3["status"] == "PARTIAL_WITH_ERRORS"
    assert len(body3["errors"]) == 3


def test_003_provenance_links_or_explicit_unsupported(
    seeded_client: tuple[TestClient, Path]
) -> None:
    """Test 003 — Every claim links to evidence or is explicitly flagged unsupported/hypothetical."""
    client, _ = seeded_client
    claims = client.get("/api/claims").json()
    assert len(claims) >= 20

    hyp_found = False
    for clm in claims:
        if len(clm["supporting_evidence"]) == 0:
            assert clm["origin_type"] == "MANUAL_HYPOTHESIS"
            assert "Unsupported / hypothetical claim" in clm["explanation"]
            hyp_found = True
        else:
            assert clm["independent_support_count"] >= 1
    assert hyp_found is True


def test_004_source_independence_discounts_derived_reports(
    seeded_client: tuple[TestClient, Path]
) -> None:
    """Test 004 — Derived reports are not counted as independent corroboration."""
    client, _ = seeded_client

    brg_closed = client.get("/api/claims/CLM-BRG001-CLOSED").json()
    assert len(brg_closed["supporting_evidence"]) == 2
    assert brg_closed["independent_support_count"] == 1
    assert "SRC-NEWS-001" in brg_closed["explanation"]

    # Depth-2 derived claim (SRC-AGG-001 -> SRC-NEWS-002 -> SRC-MUN-003) remains UNCERTAIN
    pump_derived = client.get("/api/claims/CLM-FAC003-DERIVED").json()
    assert pump_derived["verification_status"] == "UNCERTAIN"


def test_005_contradictions_detected(seeded_client: tuple[TestClient, Path]) -> None:
    """Test 005 — Known contradictory claims in the synthetic dataset are detected."""
    client, _ = seeded_client
    ver = client.get("/api/verification").json()
    contra_ids = {c["id"] for c in ver["unresolved_contradictions"]}

    assert {"CLM-BRG001-CLOSED", "CLM-BRG001-OPEN"}.issubset(contra_ids)
    assert {"CLM-SEN002-HIGH", "CLM-SEN002-LOW-PUBLIC"}.issubset(contra_ids)


def test_006_temporal_reasoning_historical_change_not_contradicted(
    seeded_client: tuple[TestClient, Path]
) -> None:
    """Test 006 — Sequential status change over non-overlapping windows is SUPPORTED."""
    client, _ = seeded_client
    morning = client.get("/api/claims/CLM-BRG002-MORNING-OPEN").json()
    midday = client.get("/api/claims/CLM-BRG002-MIDDAY-RESTRICTED").json()

    assert morning["verification_status"] == "SUPPORTED"
    assert midday["verification_status"] == "SUPPORTED"
    assert "temporal state change" in midday["explanation"]


def test_007_human_review_audit_trail(seeded_client: tuple[TestClient, Path]) -> None:
    """Test 007 — Review decisions persist with timestamps and previous states."""
    client, _ = seeded_client

    before = client.get("/api/claims/CLM-BRG001-CLOSED").json()
    assert before["verification_status"] == "CONTRADICTED"

    res = client.post(
        "/api/reviews",
        json={
            "claim_id": "CLM-BRG001-CLOSED",
            "new_status": "SUPPORTED",
            "actor": "duty.engineer.janssens",
            "reason": "Physical lock confirmed on both bridge gates; commuter camera had stale cached frame.",
        },
    )
    assert res.status_code == 201
    audit = res.json()
    assert audit["previous_state_json"]["verification_status"] == "CONTRADICTED"
    assert audit["new_state_json"]["verification_status"] == "SUPPORTED"
    assert audit["timestamp"]

    after = client.get("/api/claims/CLM-BRG001-CLOSED").json()
    assert after["verification_status"] == "SUPPORTED"
    assert after["version"] == before["version"] + 1


def test_008_integrated_interface_backend_consistency(
    seeded_client: tuple[TestClient, Path]
) -> None:
    """Test 008 — Globe entities, knowledge graph, entity inspector, and timeline align."""
    client, _ = seeded_client

    entities = client.get("/api/entities").json()
    detail = client.get("/api/entities/ENT-BRG-001").json()
    graph = client.get("/api/graph?focus_entity_id=ENT-BRG-001").json()
    timeline = client.get("/api/timeline?entity_id=ENT-BRG-001").json()
    dash = client.get("/api/dashboard").json()

    ent_summary = next(e for e in entities if e["id"] == "ENT-BRG-001")
    assert ent_summary["name"] == detail["name"] == "Sint-Maartensbrug"
    assert ent_summary["primary_verification_status"] == detail["primary_verification_status"]
    assert any(n["id"] == "ent:ENT-BRG-001" for n in graph["nodes"])
    assert len(timeline) >= 3
    assert dash["totals"]["entities"] == len(entities)


def test_009_reproducibility_deterministic_reset(
    seeded_client: tuple[TestClient, Path]
) -> None:
    """Test 009 — Resetting and reloading synthetic dataset yields equivalent deterministic state."""
    client, _ = seeded_client

    baseline_dash = client.get("/api/dashboard").json()
    baseline_claims = {
        c["id"]: (c["verification_status"], c["independent_support_count"])
        for c in client.get("/api/claims").json()
    }

    # Mutate database
    client.post(
        "/api/observations",
        json={
            "entity_id": "ENT-SEN-001",
            "source_name": "Temporary Mutation",
            "source_type": "MANUAL_ENTRY",
            "observed_at": "2026-11-14T11:59:00Z",
            "observed_property": "water_level_m",
            "observed_value": "4.99",
            "measurement_unit": "m",
            "create_claim": True,
        },
    )
    assert client.get("/api/dashboard").json()["totals"]["observations"] > baseline_dash["totals"]["observations"]

    # Deterministic reset
    reset_resp = client.post("/api/system/reset")
    assert reset_resp.status_code == 200

    restored_dash = client.get("/api/dashboard").json()
    restored_claims = {
        c["id"]: (c["verification_status"], c["independent_support_count"])
        for c in client.get("/api/claims").json()
    }

    assert restored_dash["totals"] == baseline_dash["totals"]
    assert restored_dash["claims_by_status"] == baseline_dash["claims_by_status"]
    assert restored_claims == baseline_claims


def test_010_openapi_and_input_validation_guards(
    seeded_client: tuple[TestClient, Path]
) -> None:
    """Test 010 — OpenAPI schema generation and strict input validation contracts."""
    client, _ = seeded_client

    openapi = client.get("/api/openapi.json")
    assert openapi.status_code == 200
    paths = openapi.json()["paths"]
    for required_prefix in [
        "/api/health",
        "/api/entities",
        "/api/sources",
        "/api/observations",
        "/api/claims",
        "/api/relationships",
        "/api/events",
        "/api/verification",
        "/api/reviews",
        "/api/timeline",
        "/api/search",
        "/api/import/file",
        "/api/dashboard",
    ]:
        assert required_prefix in paths

    # Strict extra="forbid" rejects unexpected fields
    bad_req = client.post(
        "/api/reviews",
        json={
            "claim_id": "CLM-BRG001-OPEN",
            "new_status": "SUPPORTED",
            "actor": "tester",
            "reason": "Valid length reason string",
            "unexpected_injected_field": "rejected",
        },
    )
    assert bad_req.status_code == 422
