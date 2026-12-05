"""Documented REST API endpoints covering World Model, Verification, Analysis, and Import (Section 14)."""

from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Body, Depends, File, Form, HTTPException, Query, UploadFile, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from backend.app.analysis.engine import (
    build_claim_out,
    build_dashboard_summary,
    build_knowledge_graph,
    build_source_out,
    build_timeline_entries,
    build_verification_workspace_summary,
    get_entity_detail,
    global_search,
    list_all_claims_out,
    list_entities_filtered,
    list_events_out,
)
from backend.app.core.config import get_settings
from backend.app.core.database import get_db, get_engine
from backend.app.core.enums import SourceType
from backend.app.data_fusion.pipeline import (
    ingest_dataset_payload,
    ingest_manual_observation,
    seed_synthetic_demonstration,
)
from backend.app.models.entities import (
    Claim,
    ClaimEvidence,
    Entity,
    Observation,
    Relationship,
    ReviewAuditRecord,
    Source,
)
from backend.app.schemas.domain import (
    AmbiguousMatchOut,
    AmbiguousMatchResolveRequest,
    ClaimOut,
    DashboardSummaryOut,
    EntityDetailOut,
    EntitySummaryOut,
    EventOut,
    GraphPayloadOut,
    HealthOut,
    ImportResultOut,
    ManualObservationCreate,
    ObservationOut,
    RelationshipOut,
    ReviewAuditOut,
    ReviewCreateRequest,
    SearchResultsOut,
    SourceOut,
    TimelineEntryOut,
    VerificationSummaryOut,
)
from backend.app.verification.rules import resolve_source_lineage
from backend.app.verification.service import (
    evaluate_claims_in_db,
    load_source_nodes,
    resolve_ambiguous_match,
    submit_human_claim_review,
)

api_router = APIRouter(prefix="/api")


class RawDatasetImportRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    format_name: str = Field(..., description="csv, json, or geojson")
    content: str = Field(..., min_length=1, max_length=5_242_880)
    source_name: str = Field(..., min_length=2, max_length=255)
    source_type: SourceType = SourceType.SYNTHETIC_DATASET
    original_reference: str = Field(default="manual://raw-import", max_length=512)
    licence: str | None = Field(default="CC0-1.0 / Synthetic Demo", max_length=255)
    parent_source_id: str | None = Field(default=None, max_length=64)


@api_router.get("/health", response_model=HealthOut, tags=["System"])
def get_health() -> HealthOut:
    """Return service health, synthetic mode status, and active verification settings."""
    settings = get_settings()
    engine = get_engine()
    return HealthOut(
        status="ok",
        app_name=settings.app_name,
        subtitle=settings.app_subtitle,
        version=settings.app_version,
        environment=settings.environment,
        synthetic_mode=settings.synthetic_mode,
        database_dialect=engine.dialect.name,
        reference_time_utc=settings.reference_time_utc,
        freshness_threshold_hours=settings.default_freshness_hours,
    )


@api_router.get("/dashboard", response_model=DashboardSummaryOut, tags=["Analysis"])
def get_dashboard(db: Session = Depends(get_db)) -> DashboardSummaryOut:
    """Calculate live world-model, source, event, and verification metrics from persistent storage."""
    return build_dashboard_summary(db)


@api_router.get("/entities", response_model=list[EntitySummaryOut], tags=["World Model"])
def list_entities(
    entity_type: str | None = Query(default=None),
    verification_status: str | None = Query(default=None),
    source_id: str | None = Query(default=None),
    search: str | None = Query(default=None),
    observed_after: datetime | None = Query(default=None),
    observed_before: datetime | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list[EntitySummaryOut]:
    """List World Model entities with optional filtering by type, verification status, source, or time."""
    return list_entities_filtered(
        db,
        entity_type=entity_type,
        verification_status=verification_status,
        source_id=source_id,
        search=search,
        observed_after=observed_after,
        observed_before=observed_before,
    )


@api_router.get("/entities/{entity_id}", response_model=EntityDetailOut, tags=["World Model"])
def get_entity(entity_id: str, db: Session = Depends(get_db)) -> EntityDetailOut:
    """Retrieve complete entity context: claims, provenance, observations, relationships, events, and summary."""
    try:
        return get_entity_detail(db, entity_id)
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@api_router.get("/sources", response_model=list[SourceOut], tags=["Sources"])
def list_sources(
    source_type: str | None = Query(default=None),
    derived_only: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> list[SourceOut]:
    """List registered information sources including SHA-256 content hashes and derivation lineage."""
    stmt = select(Source).order_by(Source.ingested_at.desc())
    if source_type:
        stmt = stmt.where(Source.source_type == source_type.upper())
    if derived_only:
        stmt = stmt.where(Source.parent_source_id.is_not(None))

    sources = list(db.scalars(stmt).all())
    nodes = load_source_nodes(db)
    obs_counts = dict(
        db.execute(
            select(Observation.source_id, func.count(Observation.id)).group_by(Observation.source_id)
        ).all()
    )
    return [build_source_out(s, nodes, int(obs_counts.get(s.id, 0))) for s in sources]


@api_router.get("/sources/{source_id}", response_model=SourceOut, tags=["Sources"])
def get_source(source_id: str, db: Session = Depends(get_db)) -> SourceOut:
    src = db.get(Source, source_id)
    if src is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=f"Source '{source_id}' not found."
        )
    nodes = load_source_nodes(db)
    cnt = (
        db.scalar(
            select(func.count()).select_from(Observation).where(Observation.source_id == source_id)
        )
        or 0
    )
    return build_source_out(src, nodes, int(cnt))


@api_router.get("/observations", response_model=list[ObservationOut], tags=["Observations"])
def list_observations(
    entity_id: str | None = Query(default=None),
    source_id: str | None = Query(default=None),
    observed_property: str | None = Query(default=None),
    limit: int = Query(default=200, ge=1, le=1000),
    db: Session = Depends(get_db),
) -> list[ObservationOut]:
    """List normalised observations alongside preserved raw values and units."""
    stmt = select(Observation).order_by(Observation.observed_at.desc()).limit(limit)
    if entity_id:
        stmt = stmt.where(Observation.entity_id == entity_id)
    if source_id:
        stmt = stmt.where(Observation.source_id == source_id)
    if observed_property:
        stmt = stmt.where(Observation.observed_property == observed_property)

    rows = list(db.scalars(stmt).all())
    entity_names = {e.id: e.name for e in db.scalars(select(Entity)).all()}
    source_names = {s.id: s.name for s in db.scalars(select(Source)).all()}
    nodes = load_source_nodes(db)

    return [
        ObservationOut(
            id=o.id,
            entity_id=o.entity_id,
            entity_name=entity_names.get(o.entity_id),
            source_id=o.source_id,
            source_name=source_names.get(o.source_id),
            root_source_id=resolve_source_lineage(o.source_id, nodes).root_source_id,
            observed_at=o.observed_at,
            ingested_at=o.ingested_at,
            observed_property=o.observed_property,
            raw_property=o.raw_property,
            observed_value=o.observed_value,
            numeric_value=o.numeric_value,
            raw_value=o.raw_value,
            measurement_unit=o.measurement_unit,
            raw_unit=o.raw_unit,
            is_unknown=o.is_unknown,
            quality_notes=o.quality_notes,
        )
        for o in rows
    ]


@api_router.post(
    "/observations",
    response_model=dict[str, str | None],
    status_code=status.HTTP_201_CREATED,
    tags=["Observations"],
)
def create_manual_observation(
    payload: ManualObservationCreate,
    db: Session = Depends(get_db),
) -> dict[str, str | None]:
    """Register a manually entered observation and trigger deterministic claim verification."""
    try:
        obs_id, clm_id = ingest_manual_observation(db, payload)
        return {"observation_id": obs_id, "claim_id": clm_id}
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)
        ) from exc


@api_router.get("/claims", response_model=list[ClaimOut], tags=["Claims"])
def list_claims(
    verification_status: str | None = Query(default=None),
    entity_id: str | None = Query(default=None),
    stale_only: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> list[ClaimOut]:
    """List claims with supporting/contradicting evidence, derivation lineage, and explanations."""
    return list_all_claims_out(
        db,
        verification_status=verification_status,
        entity_id=entity_id,
        stale_only=stale_only,
    )


@api_router.get("/claims/{claim_id}", response_model=ClaimOut, tags=["Claims"])
def get_claim(claim_id: str, db: Session = Depends(get_db)) -> ClaimOut:
    clm = db.scalar(
        select(Claim)
        .where(Claim.id == claim_id)
        .options(selectinload(Claim.evidence_links).selectinload(ClaimEvidence.observation))
    )
    if clm is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=f"Claim '{claim_id}' not found."
        )
    entity_names = {e.id: e.name for e in db.scalars(select(Entity)).all()}
    sources_map = {s.id: s for s in db.scalars(select(Source)).all()}
    nodes = load_source_nodes(db)
    revs = list(
        db.scalars(
            select(ReviewAuditRecord)
            .where(
                ReviewAuditRecord.target_record_type == "CLAIM",
                ReviewAuditRecord.target_record_id == claim_id,
            )
            .order_by(ReviewAuditRecord.timestamp.desc())
        ).all()
    )
    return build_claim_out(clm, entity_names, sources_map, nodes, {claim_id: revs})


@api_router.get("/relationships", response_model=list[RelationshipOut], tags=["World Model"])
def list_relationships(
    entity_id: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list[RelationshipOut]:
    stmt = select(Relationship).options(selectinload(Relationship.evidence_links))
    if entity_id:
        stmt = stmt.where(
            (Relationship.source_entity_id == entity_id)
            | (Relationship.target_entity_id == entity_id)
        )
    entity_names = {e.id: e.name for e in db.scalars(select(Entity)).all()}
    rels = db.scalars(stmt).all()
    return [
        RelationshipOut(
            id=r.id,
            source_entity_id=r.source_entity_id,
            source_entity_name=entity_names.get(r.source_entity_id),
            target_entity_id=r.target_entity_id,
            target_entity_name=entity_names.get(r.target_entity_id),
            relationship_type=r.relationship_type,
            description=r.description,
            valid_from=r.valid_from,
            valid_to=r.valid_to,
            evidence_source_ids=[el.source_id for el in r.evidence_links],
            evidence_observation_ids=[
                el.observation_id for el in r.evidence_links if el.observation_id
            ],
        )
        for r in rels
    ]


@api_router.get("/events", response_model=list[EventOut], tags=["Events"])
def list_events(db: Session = Depends(get_db)) -> list[EventOut]:
    return list_events_out(db)


@api_router.get("/graph", response_model=GraphPayloadOut, tags=["Analysis"])
def get_knowledge_graph(
    focus_entity_id: str | None = Query(default=None),
    include_sources: bool = Query(default=True),
    include_claims: bool = Query(default=True),
    verification_status: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> GraphPayloadOut:
    """Return Cytoscape-compatible graph of Entities, Claims, Sources, Relationships, and Derivations."""
    return build_knowledge_graph(
        db,
        focus_entity_id=focus_entity_id,
        include_sources=include_sources,
        include_claims=include_claims,
        verification_status=verification_status,
    )


@api_router.get("/verification", response_model=VerificationSummaryOut, tags=["Verification"])
def get_verification_workspace(db: Session = Depends(get_db)) -> VerificationSummaryOut:
    """Return unresolved contradictions, uncertain/stale claims, ambiguous matches, and audit trail."""
    return build_verification_workspace_summary(db)


@api_router.post("/verification/recompute", response_model=dict[str, int], tags=["Verification"])
def recompute_verification(db: Session = Depends(get_db)) -> dict[str, int]:
    """Re-run deterministic verification rules across non-reviewed claims."""
    updated = evaluate_claims_in_db(db, respect_human_reviews=True)
    db.commit()
    return {"claims_evaluated": updated}


@api_router.post(
    "/verification/ambiguous-matches/{match_id}/resolve",
    response_model=AmbiguousMatchOut,
    tags=["Verification"],
)
def resolve_ambiguous_entity(
    match_id: str,
    payload: AmbiguousMatchResolveRequest,
    db: Session = Depends(get_db),
) -> AmbiguousMatchOut:
    """Adjudicate a flagged ambiguous entity reference with audit history."""
    try:
        match_rec, _audit = resolve_ambiguous_match(
            db,
            match_id=match_id,
            action=payload.action,
            resolved_entity_id=payload.resolved_entity_id,
            actor=payload.actor,
            reason=payload.reason,
        )
        db.commit()
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    entity_names = {e.id: e.name for e in db.scalars(select(Entity)).all()}
    return AmbiguousMatchOut(
        id=match_rec.id,
        source_id=match_rec.source_id,
        raw_entity_name=match_rec.raw_entity_name,
        entity_type_hint=match_rec.entity_type_hint,
        latitude=match_rec.latitude,
        longitude=match_rec.longitude,
        candidate_entity_ids=list(match_rec.candidate_entity_ids_json or []),
        candidate_entity_names=[
            entity_names.get(cid, cid) for cid in (match_rec.candidate_entity_ids_json or [])
        ],
        raw_payload_json=dict(match_rec.raw_payload_json or {}),
        match_reason=match_rec.match_reason,
        resolution_status=match_rec.resolution_status,
        resolved_entity_id=match_rec.resolved_entity_id,
        created_at=match_rec.created_at,
        updated_at=match_rec.updated_at,
    )


@api_router.get("/reviews", response_model=list[ReviewAuditOut], tags=["Reviews"])
def list_reviews(
    target_record_id: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
) -> list[ReviewAuditOut]:
    """List append-only human review and audit records."""
    stmt = select(ReviewAuditRecord).order_by(ReviewAuditRecord.timestamp.desc()).limit(limit)
    if target_record_id:
        stmt = stmt.where(ReviewAuditRecord.target_record_id == target_record_id)
    return [ReviewAuditOut.model_validate(r) for r in db.scalars(stmt).all()]


@api_router.post(
    "/reviews",
    response_model=ReviewAuditOut,
    status_code=status.HTTP_201_CREATED,
    tags=["Reviews"],
)
def create_review(
    payload: ReviewCreateRequest,
    db: Session = Depends(get_db),
) -> ReviewAuditOut:
    """Submit a human review decision on a claim, preserving previous state in the audit log."""
    try:
        _clm, audit = submit_human_claim_review(
            db,
            claim_id=payload.claim_id,
            new_status=payload.new_status,
            actor=payload.actor,
            reason=payload.reason,
        )
        db.commit()
        return ReviewAuditOut.model_validate(audit)
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@api_router.get("/timeline", response_model=list[TimelineEntryOut], tags=["Timeline"])
def get_timeline(
    entry_kind: str | None = Query(default=None),
    entity_id: str | None = Query(default=None),
    source_id: str | None = Query(default=None),
    sort_by: str = Query(default="observed", pattern="^(observed|ingested)$"),
    limit: int = Query(default=200, ge=1, le=500),
    db: Session = Depends(get_db),
) -> list[TimelineEntryOut]:
    """Retrieve chronological stream distinguishing observation time (`observed`) from `ingested` time."""
    return build_timeline_entries(
        db,
        entry_kind=entry_kind,
        entity_id=entity_id,
        source_id=source_id,
        sort_by=sort_by,
        limit=limit,
    )


@api_router.get("/search", response_model=SearchResultsOut, tags=["Analysis"])
def search_all(
    q: str = Query(..., min_length=1, max_length=120),
    db: Session = Depends(get_db),
) -> SearchResultsOut:
    """Search across World Model entities, claims, sources, and events."""
    return global_search(db, q)


@api_router.post("/import/file", response_model=ImportResultOut, tags=["Acquisition"])
async def import_file(
    file: UploadFile = File(...),
    format_name: str | None = Form(default=None),
    source_name: str = Form(...),
    source_type: SourceType = Form(default=SourceType.SYNTHETIC_DATASET),
    original_reference: str = Form(default="upload://file"),
    licence: str | None = Form(default="CC0-1.0 / Synthetic Demo"),
    parent_source_id: str | None = Form(default=None),
    db: Session = Depends(get_db),
) -> ImportResultOut:
    """Import a CSV, JSON, or GeoJSON file with file-size limits, SHA-256 duplicate prevention, and validation."""
    settings = get_settings()
    raw_bytes = await file.read(settings.max_import_bytes + 1)
    if len(raw_bytes) > settings.max_import_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"Uploaded file exceeds {settings.max_import_bytes} byte limit.",
        )

    inferred_fmt = format_name
    if not inferred_fmt and file.filename and "." in file.filename:
        inferred_fmt = file.filename.rsplit(".", 1)[-1].lower()
    if not inferred_fmt:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Could not determine import format; specify format_name (csv, json, geojson).",
        )

    return ingest_dataset_payload(
        db,
        payload=raw_bytes,
        format_name=inferred_fmt,
        source_name=source_name,
        source_type=source_type.value,
        original_reference=original_reference or (file.filename or "upload://file"),
        licence=licence,
        parent_source_id=parent_source_id or None,
    )


@api_router.post("/import/raw", response_model=ImportResultOut, tags=["Acquisition"])
def import_raw_text(
    request: RawDatasetImportRequest = Body(...),
    db: Session = Depends(get_db),
) -> ImportResultOut:
    """Import CSV, JSON, or GeoJSON text directly from the workstation import panel."""
    return ingest_dataset_payload(
        db,
        payload=request.content.encode("utf-8"),
        format_name=request.format_name,
        source_name=request.source_name,
        source_type=request.source_type.value,
        original_reference=request.original_reference,
        licence=request.licence,
        parent_source_id=request.parent_source_id,
    )


@api_router.post("/system/reset", response_model=dict[str, int | str], tags=["System"])
def reset_synthetic_demo(db: Session = Depends(get_db)) -> dict[str, int | str]:
    """Deterministically reset and re-seed the synthetic Valderen-aan-de-Demer database."""
    counts = seed_synthetic_demonstration(db, reset_first=True)
    return {"status": "reset_complete", **counts}
