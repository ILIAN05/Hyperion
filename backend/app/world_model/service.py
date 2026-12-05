"""Persistence service for Layer C (Dynamic World Model) records and entity matching."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.enums import (
    ClaimOriginType,
    EvidenceStance,
    VerificationStatus,
)
from backend.app.geospatial.validators import validate_and_summarise_geojson
from backend.app.models.entities import (
    AmbiguousEntityMatch,
    Claim,
    ClaimEvidence,
    Entity,
    Observation,
    Source,
)
from backend.app.normalisation.normaliser import NormalisedObservationValue, canonicalise_slug
from backend.app.world_model.matching import (
    ExistingEntityDescriptor,
    match_entity_deterministically,
)


def list_entity_descriptors(db: Session) -> list[ExistingEntityDescriptor]:
    entities = db.scalars(select(Entity)).all()
    return [
        ExistingEntityDescriptor(
            id=e.id,
            canonical_key=e.canonical_key,
            name=e.name,
            entity_type=e.entity_type,
            aliases=list(e.aliases_json or []),
            centroid_lat=e.centroid_lat,
            centroid_lon=e.centroid_lon,
        )
        for e in entities
    ]


def upsert_entity(
    db: Session,
    *,
    external_id: str | None,
    name: str,
    entity_type: str,
    description: str = "",
    aliases: list[str] | None = None,
    properties: dict[str, Any] | None = None,
    geometry_geojson: dict[str, Any] | None = None,
    created_at: datetime | None = None,
) -> Entity:
    """Create or deterministically match an Entity without overwriting dynamic claims."""
    slug = canonicalise_slug(name)
    existing: Entity | None = None
    if external_id:
        existing = db.get(Entity, external_id)
    if existing is None:
        existing = db.scalar(select(Entity).where(Entity.canonical_key == slug))

    geom_summary = (
        validate_and_summarise_geojson(geometry_geojson)
        if geometry_geojson is not None
        else None
    )

    now = created_at or datetime.now(UTC)
    if existing is not None:
        if description and not existing.description:
            existing.description = description
        merged_aliases = list(dict.fromkeys([*(existing.aliases_json or []), *(aliases or [])]))
        existing.aliases_json = merged_aliases
        if properties:
            merged_props = {**(existing.properties_json or {}), **properties}
            existing.properties_json = merged_props
        if geom_summary is not None and existing.geometry_geojson is None:
            existing.geometry_geojson = geom_summary.geometry_geojson
            existing.centroid_lat = geom_summary.centroid_lat
            existing.centroid_lon = geom_summary.centroid_lon
            existing.bbox_min_lat = geom_summary.bbox_min_lat
            existing.bbox_min_lon = geom_summary.bbox_min_lon
            existing.bbox_max_lat = geom_summary.bbox_max_lat
            existing.bbox_max_lon = geom_summary.bbox_max_lon
        existing.updated_at = now
        db.flush()
        return existing

    ent_id = external_id or f"ENT-{uuid.uuid4().hex[:8].upper()}"
    entity = Entity(
        id=ent_id,
        canonical_key=slug,
        entity_type=entity_type,
        name=name.strip(),
        description=description.strip(),
        aliases_json=list(dict.fromkeys(aliases or [])),
        properties_json=dict(properties or {}),
        geometry_geojson=geom_summary.geometry_geojson if geom_summary else None,
        centroid_lat=geom_summary.centroid_lat if geom_summary else None,
        centroid_lon=geom_summary.centroid_lon if geom_summary else None,
        bbox_min_lat=geom_summary.bbox_min_lat if geom_summary else None,
        bbox_min_lon=geom_summary.bbox_min_lon if geom_summary else None,
        bbox_max_lat=geom_summary.bbox_max_lat if geom_summary else None,
        bbox_max_lon=geom_summary.bbox_max_lon if geom_summary else None,
        created_at=now,
        updated_at=now,
    )
    db.add(entity)
    db.flush()
    return entity


def record_observation_and_optional_claim(
    db: Session,
    *,
    observation_id: str | None,
    entity_id: str,
    source_id: str,
    observed_at: datetime,
    ingested_at: datetime | None,
    normalised: NormalisedObservationValue,
    quality_notes: str | None = None,
    fingerprint: str | None = None,
    create_claim: bool = True,
    claim_id: str | None = None,
    valid_from: datetime | None = None,
    valid_to: datetime | None = None,
) -> tuple[Observation, Claim | None, bool]:
    """Persist an Observation and optionally attach/create a corresponding Claim.

    Returns `(observation, claim_or_none, was_duplicate)`.
    """
    if fingerprint:
        dup = db.scalar(
            select(Observation).where(Observation.import_fingerprint == fingerprint)
        )
        if dup is not None:
            return dup, None, True

    if db.get(Source, source_id) is None:
        raise LookupError(f"Source '{source_id}' does not exist.")
    if db.get(Entity, entity_id) is None:
        raise LookupError(f"Entity '{entity_id}' does not exist.")

    ing_dt = ingested_at or datetime.now(UTC)
    obs = Observation(
        id=observation_id or f"OBS-{uuid.uuid4().hex[:10].upper()}",
        entity_id=entity_id,
        source_id=source_id,
        observed_at=observed_at,
        ingested_at=ing_dt,
        observed_property=normalised.observed_property,
        raw_property=normalised.raw_property,
        observed_value=normalised.observed_value,
        numeric_value=normalised.numeric_value,
        raw_value=normalised.raw_value,
        measurement_unit=normalised.measurement_unit,
        raw_unit=normalised.raw_unit,
        is_unknown=normalised.is_unknown,
        quality_notes=quality_notes,
        import_fingerprint=fingerprint,
    )
    db.add(obs)
    db.flush()

    if not create_claim:
        return obs, None, False

    eff_valid_from = valid_from or observed_at
    # Check if an identical proposition `(entity_id, predicate, object_value, valid_from, valid_to)`
    # already exists so multiple corroborating sources attach to the same Claim via ClaimEvidence!
    existing_claim = db.scalar(
        select(Claim).where(
            Claim.subject_entity_id == entity_id,
            Claim.predicate == normalised.observed_property,
            Claim.object_value == normalised.observed_value,
            Claim.valid_from == eff_valid_from,
            Claim.valid_to == valid_to,
            Claim.verification_status != VerificationStatus.WITHDRAWN.value,
        )
    )

    if existing_claim is not None:
        link_exists = db.scalar(
            select(ClaimEvidence).where(
                ClaimEvidence.claim_id == existing_claim.id,
                ClaimEvidence.observation_id == obs.id,
                ClaimEvidence.stance == EvidenceStance.SUPPORTS.value,
            )
        )
        if link_exists is None:
            db.add(
                ClaimEvidence(
                    claim_id=existing_claim.id,
                    observation_id=obs.id,
                    stance=EvidenceStance.SUPPORTS.value,
                    rationale="Corroborating observation matching proposition and validity interval.",
                )
            )
            existing_claim.updated_at = ing_dt
            db.flush()
        return obs, existing_claim, False

    new_claim = Claim(
        id=claim_id or f"CLM-{uuid.uuid4().hex[:10].upper()}",
        subject_entity_id=entity_id,
        predicate=normalised.observed_property,
        object_value=normalised.observed_value,
        unit=normalised.measurement_unit,
        is_unknown=normalised.is_unknown,
        valid_from=eff_valid_from,
        valid_to=valid_to,
        verification_status=VerificationStatus.UNREVIEWED.value,
        origin_type=ClaimOriginType.OBSERVATION_DERIVED.value,
        is_stale=False,
        version=1,
        explanation="Pending deterministic verification pass.",
        created_at=ing_dt,
        updated_at=ing_dt,
    )
    db.add(new_claim)
    db.flush()
    db.add(
        ClaimEvidence(
            claim_id=new_claim.id,
            observation_id=obs.id,
            stance=EvidenceStance.SUPPORTS.value,
            rationale="Primary observation originating this claim.",
        )
    )
    db.flush()
    return obs, new_claim, False


def resolve_or_flag_entity_reference(
    db: Session,
    *,
    source_id: str,
    entity_ref: str,
    entity_type_hint: str | None,
    latitude: float | None,
    longitude: float | None,
    raw_payload: dict[str, Any],
) -> tuple[str | None, AmbiguousEntityMatch | None]:
    """Match an incoming entity reference or create an AmbiguousEntityMatch record if uncertain."""
    descriptors = list_entity_descriptors(db)
    decision = match_entity_deterministically(
        entity_ref=entity_ref,
        existing_entities=descriptors,
        entity_type_hint=entity_type_hint,
        latitude=latitude,
        longitude=longitude,
    )
    if decision.outcome == "MATCHED":
        return decision.matched_entity_id, None

    if decision.outcome == "AMBIGUOUS":
        amb = AmbiguousEntityMatch(
            id=f"AMB-{uuid.uuid4().hex[:8].upper()}",
            source_id=source_id,
            raw_entity_name=entity_ref,
            entity_type_hint=entity_type_hint,
            latitude=latitude,
            longitude=longitude,
            candidate_entity_ids_json=decision.candidate_entity_ids,
            raw_payload_json=raw_payload,
            match_reason=decision.reason,
        )
        db.add(amb)
        db.flush()
        return None, amb

    return None, None
