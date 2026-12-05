"""Automated unit and domain integration tests across Layers A, B, C, D, Geospatial, and Synthetic Data.

Runs without external network services and validates core epistemological, geospatial,
normalisation, entity-matching, source-independence, temporal, and contradiction rules.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

from backend.app.acquisition.importer import (
    AcquisitionRejectError,
    compute_content_hash,
    parse_csv_observations,
    parse_geojson_features,
)
from backend.app.core.enums import ClaimOriginType, VerificationStatus
from backend.app.geospatial.validators import (
    GeospatialValidationError,
    haversine_distance_m,
    validate_and_summarise_geojson,
    validate_lat_lon,
)
from backend.app.normalisation.normaliser import (
    normalise_observation_value,
    normalise_timestamp_utc,
)
from backend.app.verification.rules import (
    EvidenceObservationInput,
    PeerClaimInput,
    SourceNode,
    evaluate_claim,
    resolve_source_lineage,
)
from backend.app.world_model.matching import (
    ExistingEntityDescriptor,
    match_entity_deterministically,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
SYNTHETIC_DIR = REPO_ROOT / "data" / "synthetic"


def test_layer_b_unit_and_timestamp_normalisation_preserves_raw_values() -> None:
    norm_cm = normalise_observation_value("water_level_cm", "442", "cm")
    assert norm_cm.observed_property == "water_level_m"
    assert norm_cm.observed_value == "4.42"
    assert norm_cm.numeric_value == pytest.approx(4.42)
    assert norm_cm.measurement_unit == "m"
    assert norm_cm.raw_value == "442"
    assert norm_cm.raw_unit == "cm"
    assert norm_cm.is_unknown is False

    norm_wind = normalise_observation_value("wind_speed_kmh", "39.6", "km/h")
    assert norm_wind.observed_property == "wind_speed_m_s"
    assert norm_wind.numeric_value == pytest.approx(11.0)
    assert norm_wind.measurement_unit == "m/s"

    norm_unknown = normalise_observation_value("load_limit_tonnes", "UNKNOWN", "t")
    assert norm_unknown.is_unknown is True
    assert norm_unknown.observed_value == "UNKNOWN"
    assert norm_unknown.numeric_value is None

    dt = normalise_timestamp_utc("2026-11-14T08:15:00Z")
    assert dt == datetime(2026, 11, 14, 8, 15, 0, tzinfo=UTC)


def test_geospatial_wgs84_and_polygon_closure_validation() -> None:
    lat, lon = validate_lat_lon(50.9606, 4.7755)
    assert (lat, lon) == (50.9606, 4.7755)

    with pytest.raises(GeospatialValidationError):
        validate_lat_lon(195.0, 4.77)

    # Unclosed polygon ring must fail
    with pytest.raises(GeospatialValidationError, match="closed"):
        validate_and_summarise_geojson(
            {
                "type": "Polygon",
                "coordinates": [[[4.75, 50.95], [4.76, 50.95], [4.76, 50.96], [4.75, 50.96]]],
            }
        )

    dist = haversine_distance_m(50.9606, 4.7755, 50.9582, 4.7630)
    assert 800.0 < dist < 1100.0


def test_layer_a_synthetic_dataset_files_and_invalid_sample_reporting() -> None:
    geojson_bytes = (SYNTHETIC_DIR / "entities_infrastructure.geojson").read_bytes()
    geo_batch = parse_geojson_features(geojson_bytes)
    assert len(geo_batch.errors) == 0
    assert len(geo_batch.entities) == 25

    csv_bytes = (SYNTHETIC_DIR / "observations_telemetry.csv").read_bytes()
    csv_batch = parse_csv_observations(csv_bytes, source_key="SRC-SEN-NET")
    assert len(csv_batch.errors) == 0
    assert len(csv_batch.observations) == 48

    # Invalid CSV rows must generate understandable row-level errors without silent drop
    bad_bytes = (SYNTHETIC_DIR / "invalid_samples_test.csv").read_bytes()
    bad_batch = parse_csv_observations(bad_bytes, source_key="SRC-TEST")
    assert len(bad_batch.errors) == 3
    assert len(bad_batch.observations) == 1
    error_fields = {issue.field for issue in bad_batch.errors}
    assert {"entity_ref", "observed_at", "coordinates"} == error_fields

    # Enforce payload byte size cap
    with pytest.raises(AcquisitionRejectError, match="exceeds maximum limit"):
        parse_csv_observations(csv_bytes, source_key="SRC-SEN-NET", max_bytes=32)

    # Deterministic SHA-256 content hash
    assert compute_content_hash(csv_bytes) == compute_content_hash(csv_bytes)


def test_layer_c_deterministic_entity_matching_flags_ambiguous_candidates() -> None:
    entities = [
        ExistingEntityDescriptor(
            id="ENT-BRG-001",
            canonical_key="sint-maartensbrug",
            name="Sint-Maartensbrug",
            entity_type="BRIDGE",
            aliases=["Saint-Martin Bridge"],
            centroid_lat=50.9606,
            centroid_lon=4.7755,
        ),
        ExistingEntityDescriptor(
            id="ENT-BRG-003",
            canonical_key="molenbeek-footbridge",
            name="Molenbeek Footbridge",
            entity_type="BRIDGE",
            aliases=["Molenbeek Pedestrian Crossing"],
            centroid_lat=50.9582,
            centroid_lon=4.7630,
        ),
    ]

    exact = match_entity_deterministically("ENT-BRG-001", entities)
    assert exact.outcome == "MATCHED"
    assert exact.matched_entity_id == "ENT-BRG-001"

    alias = match_entity_deterministically("Saint-Martin Bridge", entities)
    assert alias.outcome == "MATCHED"
    assert alias.matched_entity_id == "ENT-BRG-001"

    # Proximity candidate lacking exact ID/alias must be flagged AMBIGUOUS, never auto-merged!
    ambiguous = match_entity_deterministically(
        "West Valder River Crossing",
        entities,
        entity_type_hint="BRIDGE",
        latitude=50.9594,
        longitude=4.7692,
        spatial_ambiguity_radius_m=600.0,
    )
    assert ambiguous.outcome == "AMBIGUOUS"
    assert ambiguous.matched_entity_id is None
    assert set(ambiguous.candidate_entity_ids) == {"ENT-BRG-001", "ENT-BRG-003"}


def test_layer_d_source_independence_contradictions_temporal_and_staleness() -> None:
    sources_raw = json.loads((SYNTHETIC_DIR / "sources.json").read_text(encoding="utf-8"))
    sources_by_id = {
        s["id"]: SourceNode(
            id=s["id"],
            name=s["name"],
            source_type=s["source_type"],
            parent_source_id=s["parent_source_id"],
        )
        for s in sources_raw
    }

    # Depth-2 transitive lineage check: SRC-AGG-001 -> SRC-NEWS-002 -> SRC-MUN-003
    agg_lineage = resolve_source_lineage("SRC-AGG-001", sources_by_id)
    assert agg_lineage.root_source_id == "SRC-MUN-003"
    assert agg_lineage.derivation_depth == 2
    assert agg_lineage.chain == ["SRC-AGG-001", "SRC-NEWS-002", "SRC-MUN-003"]

    ref_time = datetime(2026, 11, 14, 12, 0, 0, tzinfo=UTC)

    # Test 004 & Test 005: Sint-Maartensbrug overlapping CLOSED (with derived news repeat) vs OPEN
    clm_closed = PeerClaimInput(
        claim_id="CLM-BRG001-CLOSED",
        subject_entity_id="ENT-BRG-001",
        predicate="operational_status",
        object_value="CLOSED",
        numeric_value=None,
        is_unknown=False,
        valid_from=datetime(2026, 11, 14, 8, 0, tzinfo=UTC),
        valid_to=datetime(2026, 11, 14, 18, 0, tzinfo=UTC),
        verification_status="UNREVIEWED",
        supporting_observations=[
            EvidenceObservationInput(
                observation_id="OBS-001",
                source_id="SRC-MUN-001",
                observed_at=datetime(2026, 11, 14, 8, 10, tzinfo=UTC),
                observed_property="operational_status",
                observed_value="CLOSED",
                numeric_value=None,
                is_unknown=False,
            ),
            EvidenceObservationInput(
                observation_id="OBS-002",
                source_id="SRC-NEWS-001",  # Derived from SRC-MUN-001!
                observed_at=datetime(2026, 11, 14, 9, 40, tzinfo=UTC),
                observed_property="operational_status",
                observed_value="CLOSED",
                numeric_value=None,
                is_unknown=False,
            ),
        ],
    )
    clm_open = PeerClaimInput(
        claim_id="CLM-BRG001-OPEN",
        subject_entity_id="ENT-BRG-001",
        predicate="operational_status",
        object_value="OPEN",
        numeric_value=None,
        is_unknown=False,
        valid_from=datetime(2026, 11, 14, 8, 30, tzinfo=UTC),
        valid_to=datetime(2026, 11, 14, 14, 0, tzinfo=UTC),
        verification_status="UNREVIEWED",
        supporting_observations=[
            EvidenceObservationInput(
                observation_id="OBS-003",
                source_id="SRC-PUB-001",
                observed_at=datetime(2026, 11, 14, 9, 5, tzinfo=UTC),
                observed_property="operational_status",
                observed_value="OPEN",
                numeric_value=None,
                is_unknown=False,
            )
        ],
    )

    eval_closed = evaluate_claim(
        target=clm_closed,
        origin_type=ClaimOriginType.OBSERVATION_DERIVED.value,
        peer_claims=[clm_closed, clm_open],
        sources_by_id=sources_by_id,
        reference_time_utc=ref_time,
    )
    assert eval_closed.status == VerificationStatus.CONTRADICTED
    assert eval_closed.independent_support_roots == ["SRC-MUN-001"]  # Derived SRC-NEWS-001 discounted!
    assert eval_closed.independent_contradict_roots == ["SRC-PUB-001"]
    assert len(eval_closed.discounted_derived_sources) == 1
    assert "SRC-NEWS-001" in eval_closed.explanation

    # Test 006: Oosterveld Viaduct sequential non-overlapping transition is SUPPORTED, NOT CONTRADICTED
    clm_morning = PeerClaimInput(
        claim_id="CLM-BRG002-MORNING",
        subject_entity_id="ENT-BRG-002",
        predicate="operational_status",
        object_value="OPEN",
        numeric_value=None,
        is_unknown=False,
        valid_from=datetime(2026, 11, 14, 6, 0, tzinfo=UTC),
        valid_to=datetime(2026, 11, 14, 10, 0, tzinfo=UTC),
        verification_status="UNREVIEWED",
        supporting_observations=[
            EvidenceObservationInput(
                observation_id="OBS-004",
                source_id="SRC-RD-001",
                observed_at=datetime(2026, 11, 14, 6, 15, tzinfo=UTC),
                observed_property="operational_status",
                observed_value="OPEN",
                numeric_value=None,
                is_unknown=False,
            )
        ],
    )
    clm_midday = PeerClaimInput(
        claim_id="CLM-BRG002-MIDDAY",
        subject_entity_id="ENT-BRG-002",
        predicate="operational_status",
        object_value="RESTRICTED_HEAVY_VEHICLES",
        numeric_value=None,
        is_unknown=False,
        valid_from=datetime(2026, 11, 14, 10, 0, tzinfo=UTC),
        valid_to=datetime(2026, 11, 14, 18, 0, tzinfo=UTC),
        verification_status="UNREVIEWED",
        supporting_observations=[
            EvidenceObservationInput(
                observation_id="OBS-005",
                source_id="SRC-MUN-001",
                observed_at=datetime(2026, 11, 14, 10, 2, tzinfo=UTC),
                observed_property="operational_status",
                observed_value="RESTRICTED_HEAVY_VEHICLES",
                numeric_value=None,
                is_unknown=False,
            ),
            EvidenceObservationInput(
                observation_id="OBS-006",
                source_id="SRC-RD-001",
                observed_at=datetime(2026, 11, 14, 10, 15, tzinfo=UTC),
                observed_property="operational_status",
                observed_value="RESTRICTED_HEAVY_VEHICLES",
                numeric_value=None,
                is_unknown=False,
            ),
        ],
    )
    eval_midday = evaluate_claim(
        target=clm_midday,
        origin_type=ClaimOriginType.OBSERVATION_DERIVED.value,
        peer_claims=[clm_morning, clm_midday],
        sources_by_id=sources_by_id,
        reference_time_utc=ref_time,
    )
    assert eval_midday.status == VerificationStatus.SUPPORTED
    assert eval_midday.historical_prior_claim_ids == ["CLM-BRG002-MORNING"]
    assert "legitimate temporal state change" in eval_midday.explanation

    # Staleness rule: WL-04 38-hour old water level -> UNCERTAIN + is_stale=True
    clm_stale = PeerClaimInput(
        claim_id="CLM-SEN004-STALE",
        subject_entity_id="ENT-SEN-004",
        predicate="water_level_m",
        object_value="3.12",
        numeric_value=3.12,
        is_unknown=False,
        valid_from=datetime(2026, 11, 12, 22, 0, tzinfo=UTC),
        valid_to=None,
        verification_status="UNREVIEWED",
        supporting_observations=[
            EvidenceObservationInput(
                observation_id="OBS-012",
                source_id="SRC-SEN-NET",
                observed_at=datetime(2026, 11, 12, 22, 0, tzinfo=UTC),
                observed_property="water_level_m",
                observed_value="3.12",
                numeric_value=3.12,
                is_unknown=False,
            )
        ],
    )
    eval_stale = evaluate_claim(
        target=clm_stale,
        origin_type=ClaimOriginType.OBSERVATION_DERIVED.value,
        peer_claims=[clm_stale],
        sources_by_id=sources_by_id,
        reference_time_utc=ref_time,
    )
    assert eval_stale.is_stale is True
    assert eval_stale.status == VerificationStatus.UNCERTAIN

    # Test 003: Hypothetical / unsupported claim without observations is explicitly flagged
    clm_hyp = PeerClaimInput(
        claim_id="CLM-HYP-01",
        subject_entity_id="ENT-FLD-003",
        predicate="remaining_storage_hours",
        object_value="9.5",
        numeric_value=9.5,
        is_unknown=False,
        valid_from=ref_time,
        valid_to=None,
        verification_status="UNCERTAIN",
        supporting_observations=[],
    )
    eval_hyp = evaluate_claim(
        target=clm_hyp,
        origin_type=ClaimOriginType.MANUAL_HYPOTHESIS.value,
        peer_claims=[clm_hyp],
        sources_by_id=sources_by_id,
        reference_time_utc=ref_time,
    )
    assert eval_hyp.status == VerificationStatus.UNCERTAIN
    assert "Unsupported / hypothetical claim" in eval_hyp.explanation
