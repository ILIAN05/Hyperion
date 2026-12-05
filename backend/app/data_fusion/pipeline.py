"""End-to-end Data Fusion Pipeline and Deterministic Synthetic Scenario Seeder."""

from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.acquisition.importer import (
    AcquisitionRejectError,
    compute_content_hash,
    compute_observation_fingerprint,
    parse_csv_observations,
    parse_geojson_features,
    parse_json_dataset,
)
from backend.app.core.config import get_settings
from backend.app.core.database import init_db, reset_db
from backend.app.core.enums import (
    ClaimOriginType,
    SourceType,
    VerificationStatus,
)
from backend.app.models.entities import (
    Claim,
    Event,
    EventEntity,
    EventEvidence,
    Relationship,
    RelationshipEvidence,
    Source,
)
from backend.app.normalisation.normaliser import (
    normalise_observation_value,
    normalise_timestamp_utc,
)
from backend.app.schemas.domain import (
    ImportErrorDetail,
    ImportResultOut,
    ManualObservationCreate,
)
from backend.app.verification.service import evaluate_claims_in_db, submit_human_claim_review
from backend.app.world_model.service import (
    record_observation_and_optional_claim,
    resolve_or_flag_entity_reference,
    upsert_entity,
)


def ingest_dataset_payload(
    db: Session,
    *,
    payload: bytes,
    format_name: str,
    source_name: str,
    source_type: str = SourceType.SYNTHETIC_DATASET.value,
    original_reference: str = "upload://local-import",
    licence: str | None = "CC0-1.0 / Synthetic Civilian Demo",
    parent_source_id: str | None = None,
    source_id: str | None = None,
    ingested_at: datetime | None = None,
) -> ImportResultOut:
    """Execute Layers A -> B -> C -> D on an uploaded CSV, JSON, or GeoJSON byte payload."""
    settings = get_settings()
    content_hash = compute_content_hash(payload)

    # Layer A: Duplicate source content-hash guard
    existing_source = db.scalar(select(Source).where(Source.content_hash == content_hash))
    if existing_source is not None:
        return ImportResultOut(
            status="DUPLICATE_SKIPPED",
            source_id=existing_source.id,
            content_hash=content_hash,
            duplicate_detected=True,
            message=(
                f"Duplicate import prevented: identical SHA-256 content hash ({content_hash[:12]}…) "
                f"already registered under source '{existing_source.id}'."
            ),
        )

    fmt_clean = format_name.strip().lower().lstrip(".")
    effective_source_id = source_id or f"SRC-{uuid.uuid4().hex[:8].upper()}"

    try:
        if fmt_clean == "csv":
            batch = parse_csv_observations(
                payload, effective_source_id, max_bytes=settings.max_import_bytes
            )
        elif fmt_clean == "geojson":
            batch = parse_geojson_features(payload, max_bytes=settings.max_import_bytes)
        elif fmt_clean == "json":
            batch = parse_json_dataset(
                payload, effective_source_id, max_bytes=settings.max_import_bytes
            )
        else:
            raise AcquisitionRejectError(f"Unsupported import format '{format_name}'.")
    except AcquisitionRejectError as exc:
        return ImportResultOut(
            status="REJECTED",
            source_id=None,
            content_hash=content_hash,
            duplicate_detected=False,
            errors=[ImportErrorDetail(row_or_item="payload", field="format", message=str(exc))],
            message=str(exc),
        )

    if parent_source_id and db.get(Source, parent_source_id) is None:
        return ImportResultOut(
            status="REJECTED",
            source_id=None,
            content_hash=content_hash,
            errors=[
                ImportErrorDetail(
                    row_or_item="source",
                    field="parent_source_id",
                    message=f"Referenced parent_source_id '{parent_source_id}' does not exist.",
                )
            ],
            message=f"Unknown parent_source_id '{parent_source_id}'.",
        )

    ing_dt = ingested_at or datetime.now(UTC)
    preview_ref = payload[:240].decode("utf-8", errors="replace").replace("\n", " ")

    # Register Source record only if valid entities or observations exist (or no total failure)
    if not batch.entities and not batch.observations and batch.errors:
        return ImportResultOut(
            status="REJECTED",
            source_id=None,
            content_hash=content_hash,
            errors=[
                ImportErrorDetail(row_or_item=e.row_or_item, field=e.field, message=e.message)
                for e in batch.errors
            ],
            message=f"All records failed validation ({len(batch.errors)} error(s)); nothing imported.",
        )

    src_record = db.get(Source, effective_source_id)
    if src_record is None:
        src_record = Source(
            id=effective_source_id,
            name=source_name.strip(),
            source_type=source_type,
            original_reference=original_reference,
            licence=licence,
            ingested_at=ing_dt,
            original_content_ref=f"{fmt_clean.upper()} ({len(payload)} bytes): {preview_ref}",
            content_hash=content_hash,
            parent_source_id=parent_source_id,
        )
        db.add(src_record)
        db.flush()

    entities_count = 0
    for ent_cand in batch.entities:
        upsert_entity(
            db,
            external_id=ent_cand.external_id,
            name=ent_cand.name,
            entity_type=ent_cand.entity_type,
            description=ent_cand.description,
            aliases=ent_cand.aliases,
            properties=ent_cand.properties,
            geometry_geojson=ent_cand.geometry_geojson,
            created_at=ing_dt,
        )
        entities_count += 1

    observations_count = 0
    claims_touched = 0
    ambiguous_count = 0
    runtime_errors: list[ImportErrorDetail] = [
        ImportErrorDetail(row_or_item=e.row_or_item, field=e.field, message=e.message)
        for e in batch.errors
    ]

    for idx, obs_cand in enumerate(batch.observations):
        target_src_id = obs_cand.source_id_override or src_record.id
        if db.get(Source, target_src_id) is None:
            runtime_errors.append(
                ImportErrorDetail(
                    row_or_item=f"observation:{idx}",
                    field="source_id",
                    message=f"Referenced source_id '{target_src_id}' is not registered.",
                )
            )
            continue

        matched_ent_id, amb_record = resolve_or_flag_entity_reference(
            db,
            source_id=target_src_id,
            entity_ref=obs_cand.entity_ref,
            entity_type_hint=obs_cand.entity_type_hint,
            latitude=obs_cand.latitude,
            longitude=obs_cand.longitude,
            raw_payload={
                "entity_ref": obs_cand.entity_ref,
                "observed_at": obs_cand.observed_at.isoformat(),
                "observed_property": obs_cand.normalised.observed_property,
                "observed_value": obs_cand.normalised.observed_value,
            },
        )
        if amb_record is not None:
            ambiguous_count += 1
            continue
        if matched_ent_id is None:
            runtime_errors.append(
                ImportErrorDetail(
                    row_or_item=f"observation:{idx}",
                    field="entity_ref",
                    message=f"Unrecognised entity reference '{obs_cand.entity_ref}'.",
                )
            )
            continue

        _obs, clm, was_dup = record_observation_and_optional_claim(
            db,
            observation_id=obs_cand.external_id,
            entity_id=matched_ent_id,
            source_id=target_src_id,
            observed_at=obs_cand.observed_at,
            ingested_at=ing_dt,
            normalised=obs_cand.normalised,
            quality_notes=obs_cand.quality_notes,
            fingerprint=obs_cand.fingerprint,
            create_claim=obs_cand.create_claim,
            valid_from=obs_cand.valid_from,
            valid_to=obs_cand.valid_to,
        )
        if not was_dup:
            observations_count += 1
            if clm is not None:
                claims_touched += 1

    evaluate_claims_in_db(db)
    db.commit()

    status_code = "PARTIAL_WITH_ERRORS" if runtime_errors else "IMPORTED"
    return ImportResultOut(
        status=status_code,
        source_id=src_record.id,
        content_hash=content_hash,
        duplicate_detected=False,
        entities_created_or_matched=entities_count,
        observations_created=observations_count,
        claims_created_or_evaluated=claims_touched,
        ambiguous_matches_flagged=ambiguous_count,
        errors=runtime_errors,
        message=(
            f"Processed {fmt_clean.upper()} import via source '{src_record.id}': "
            f"{entities_count} entities, {observations_count} observations, "
            f"{ambiguous_count} ambiguous matches flagged, {len(runtime_errors)} validation issue(s)."
        ),
    )


def ingest_manual_observation(
    db: Session, payload: ManualObservationCreate
) -> tuple[str, str | None]:
    """Register a manually entered observation and run deterministic verification."""
    obs_dt = normalise_timestamp_utc(payload.observed_at)
    norm = normalise_observation_value(
        payload.observed_property,
        payload.observed_value,
        payload.measurement_unit,
    )
    ing_dt = datetime.now(UTC)

    source_id = f"SRC-MAN-{uuid.uuid4().hex[:8].upper()}"
    if payload.parent_source_id and db.get(Source, payload.parent_source_id) is None:
        raise LookupError(f"Parent source '{payload.parent_source_id}' not found.")

    src = Source(
        id=source_id,
        name=payload.source_name,
        source_type=payload.source_type.value,
        original_reference=payload.source_reference,
        licence="Internal Analyst Entry",
        ingested_at=ing_dt,
        original_content_ref=f"Manual observation on {payload.entity_id}: {norm.observed_property}",
        content_hash=None,
        parent_source_id=payload.parent_source_id,
    )
    db.add(src)
    db.flush()

    fp = compute_observation_fingerprint(
        source_id,
        payload.entity_id,
        obs_dt.isoformat(),
        norm.observed_property,
        norm.observed_value,
    )
    vf = normalise_timestamp_utc(payload.valid_from) if payload.valid_from else obs_dt
    vt = normalise_timestamp_utc(payload.valid_to) if payload.valid_to else None

    obs, clm, _ = record_observation_and_optional_claim(
        db,
        observation_id=None,
        entity_id=payload.entity_id,
        source_id=source_id,
        observed_at=obs_dt,
        ingested_at=ing_dt,
        normalised=norm,
        quality_notes=payload.quality_notes,
        fingerprint=fp,
        create_claim=payload.create_claim,
        valid_from=vf,
        valid_to=vt,
    )
    evaluate_claims_in_db(db, entity_id=payload.entity_id, predicate=norm.observed_property)
    db.commit()
    return obs.id, (clm.id if clm else None)


def seed_synthetic_demonstration(
    db: Session,
    *,
    synthetic_dir: Path | None = None,
    reset_first: bool = False,
) -> dict[str, int]:
    """Deterministically load the synthetic Valderen-aan-de-Demer flood scenario."""
    if reset_first:
        reset_db()
    else:
        init_db()

    settings = get_settings()
    data_dir = synthetic_dir or settings.synthetic_data_dir

    # Idempotency check if not resetting: if sources already seeded, return current counts
    existing_src_count = len(db.scalars(select(Source.id)).all())
    if existing_src_count > 0 and not reset_first:
        return {"already_seeded": 1, "sources": existing_src_count}

    # 1. Load canonical Sources (ordered so parents precede derived children)
    sources_path = data_dir / "sources.json"
    sources_raw = json.loads(sources_path.read_text(encoding="utf-8"))
    for s in sources_raw:
        ing_dt = normalise_timestamp_utc(s["ingested_at"])
        raw_bytes = json.dumps(s, sort_keys=True).encode("utf-8")
        db.add(
            Source(
                id=s["id"],
                name=s["name"],
                source_type=s["source_type"],
                original_reference=s["original_reference"],
                licence=s.get("licence"),
                ingested_at=ing_dt,
                original_content_ref=s.get("original_content_ref"),
                content_hash=s.get("content_hash") or compute_content_hash(raw_bytes),
                parent_source_id=s.get("parent_source_id"),
                derivation_notes=s.get("derivation_notes"),
                reliability_notes=s.get("reliability_notes"),
            )
        )
    db.flush()

    # 2. Load GeoJSON Infrastructure & Flood-Area Entities
    geojson_bytes = (data_dir / "entities_infrastructure.geojson").read_bytes()
    geo_batch = parse_geojson_features(geojson_bytes)
    base_created = datetime(2026, 11, 13, 6, 0, 0, tzinfo=UTC)
    for ent_c in geo_batch.entities:
        upsert_entity(
            db,
            external_id=ent_c.external_id,
            name=ent_c.name,
            entity_type=ent_c.entity_type,
            description=ent_c.description,
            aliases=ent_c.aliases,
            properties=ent_c.properties,
            geometry_geojson=ent_c.geometry_geojson,
            created_at=base_created,
        )

    # 3. Load CSV Telemetry & Inspection Observations
    csv_bytes = (data_dir / "observations_telemetry.csv").read_bytes()
    csv_batch = parse_csv_observations(csv_bytes, source_key="SRC-SEN-NET")
    csv_ingested_default = datetime(2026, 11, 14, 11, 50, 0, tzinfo=UTC)

    # Map explicit per-observation ingestion timestamps if present in CSV
    import csv as _csv
    import io as _io

    ingested_by_obs_id: dict[str, datetime] = {}
    claim_id_by_obs_id: dict[str, str] = {}
    for row in _csv.DictReader(_io.StringIO(csv_bytes.decode("utf-8"))):
        oid = (row.get("id") or "").strip()
        if oid and (row.get("ingested_at") or "").strip():
            ingested_by_obs_id[oid] = normalise_timestamp_utc(row["ingested_at"])
        if oid and (row.get("claim_id") or "").strip():
            claim_id_by_obs_id[oid] = row["claim_id"].strip()

    for obs_c in csv_batch.observations:
        target_src = obs_c.source_id_override or "SRC-SEN-NET"
        matched_id, _ = resolve_or_flag_entity_reference(
            db,
            source_id=target_src,
            entity_ref=obs_c.entity_ref,
            entity_type_hint=obs_c.entity_type_hint,
            latitude=obs_c.latitude,
            longitude=obs_c.longitude,
            raw_payload={"entity_ref": obs_c.entity_ref},
        )
        if matched_id is None:
            continue
        ing_ts = (
            ingested_by_obs_id.get(obs_c.external_id, csv_ingested_default)
            if obs_c.external_id
            else csv_ingested_default
        )
        explicit_clm_id = (
            claim_id_by_obs_id.get(obs_c.external_id) if obs_c.external_id else None
        )
        record_observation_and_optional_claim(
            db,
            observation_id=obs_c.external_id,
            entity_id=matched_id,
            source_id=target_src,
            observed_at=obs_c.observed_at,
            ingested_at=ing_ts,
            normalised=obs_c.normalised,
            quality_notes=obs_c.quality_notes,
            fingerprint=obs_c.fingerprint,
            create_claim=obs_c.create_claim,
            claim_id=explicit_clm_id,
            valid_from=obs_c.valid_from,
            valid_to=obs_c.valid_to,
        )

    # 4. Load Municipal & Public Reports bundle (Relationships, Events, Ambiguous Matches, Hypothetical Claim, Initial Reviews)
    reports_doc = json.loads(
        (data_dir / "municipal_and_public_reports.json").read_text(encoding="utf-8")
    )

    for rel_item in reports_doc.get("relationships", []):
        rel = Relationship(
            id=rel_item["id"],
            source_entity_id=rel_item["source_entity_id"],
            target_entity_id=rel_item["target_entity_id"],
            relationship_type=rel_item["relationship_type"],
            description=rel_item.get("description"),
            valid_from=normalise_timestamp_utc(rel_item["valid_from"])
            if rel_item.get("valid_from")
            else None,
            valid_to=normalise_timestamp_utc(rel_item["valid_to"])
            if rel_item.get("valid_to")
            else None,
            created_at=base_created,
        )
        db.add(rel)
        db.flush()
        for sid in rel_item.get("evidence_source_ids", []):
            db.add(
                RelationshipEvidence(
                    relationship_id=rel.id,
                    source_id=sid,
                    observation_id=rel_item.get("evidence_observation_id"),
                )
            )

    for ev_item in reports_doc.get("events", []):
        ev = Event(
            id=ev_item["id"],
            event_type=ev_item["event_type"],
            title=ev_item["title"],
            description=ev_item["description"],
            start_time=normalise_timestamp_utc(ev_item["start_time"]),
            end_time=normalise_timestamp_utc(ev_item["end_time"])
            if ev_item.get("end_time")
            else None,
            geometry_geojson=ev_item.get("geometry_geojson"),
            latitude=ev_item.get("latitude"),
            longitude=ev_item.get("longitude"),
            verification_status=ev_item.get(
                "verification_status", VerificationStatus.SUPPORTED.value
            ),
            created_at=normalise_timestamp_utc(ev_item.get("created_at", ev_item["start_time"])),
        )
        db.add(ev)
        db.flush()
        for eid in ev_item.get("entity_ids", []):
            db.add(EventEntity(event_id=ev.id, entity_id=eid, role="AFFECTED"))
        for sid in ev_item.get("source_ids", []):
            db.add(
                EventEvidence(
                    event_id=ev.id,
                    source_id=sid,
                    observation_id=ev_item.get("primary_observation_id"),
                )
            )

    # Process ambiguous incoming observations intentionally lacking deterministic IDs
    for amb_item in reports_doc.get("ambiguous_observations", []):
        resolve_or_flag_entity_reference(
            db,
            source_id=amb_item["source_id"],
            entity_ref=amb_item["entity_ref"],
            entity_type_hint=amb_item.get("entity_type_hint"),
            latitude=amb_item.get("latitude"),
            longitude=amb_item.get("longitude"),
            raw_payload=amb_item,
        )

    # Process explicit hypothetical/unsupported planning claim (demonstrates Test 003)
    for hyp_item in reports_doc.get("hypothetical_claims", []):
        db.add(
            Claim(
                id=hyp_item["id"],
                subject_entity_id=hyp_item["subject_entity_id"],
                predicate=hyp_item["predicate"],
                object_value=hyp_item["object_value"],
                unit=hyp_item.get("unit"),
                is_unknown=False,
                valid_from=normalise_timestamp_utc(hyp_item["valid_from"]),
                valid_to=normalise_timestamp_utc(hyp_item["valid_to"])
                if hyp_item.get("valid_to")
                else None,
                verification_status=VerificationStatus.UNCERTAIN.value,
                origin_type=ClaimOriginType.MANUAL_HYPOTHESIS.value,
                is_stale=False,
                version=1,
                explanation="Pending evaluation.",
                created_at=normalise_timestamp_utc(hyp_item["created_at"]),
                updated_at=normalise_timestamp_utc(hyp_item["created_at"]),
            )
        )
    db.flush()

    # 5. Run deterministic verification engine across all claims BEFORE applying human reviews
    evaluate_claims_in_db(
        db,
        reference_time_utc=settings.reference_time_utc,
        respect_human_reviews=False,
    )

    # 6. Apply pre-seeded human review decisions (demonstrates Test 007 audit trail)
    for rev_seed in reports_doc.get("seed_reviews", []):
        clm_obj = db.get(Claim, rev_seed["claim_id"])
        if clm_obj is not None:
            rev_obj_id = rev_seed["id"]
            _clm_updated, audit_rec = submit_human_claim_review(
                db,
                claim_id=rev_seed["claim_id"],
                new_status=VerificationStatus(rev_seed["new_status"]),
                actor=rev_seed["actor"],
                reason=rev_seed["reason"],
                review_timestamp=normalise_timestamp_utc(rev_seed["timestamp"]),
            )
            audit_rec.id = rev_obj_id

    db.commit()

    return {
        "sources": len(sources_raw),
        "entities": len(geo_batch.entities),
        "observations": len(csv_batch.observations),
        "relationships": len(reports_doc.get("relationships", [])),
        "events": len(reports_doc.get("events", [])),
    }
