"""Layer E Analytical Engine: deterministic evidence-linked summaries, graph, timeline, search, and metrics."""

from __future__ import annotations

from collections import Counter
from datetime import datetime

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from backend.app.core.config import get_settings
from backend.app.core.enums import (
    AmbiguousMatchStatus,
    EvidenceStance,
    TimelineEntryKind,
    VerificationStatus,
)
from backend.app.models.entities import (
    AmbiguousEntityMatch,
    Claim,
    ClaimEvidence,
    Entity,
    Event,
    EventEntity,
    Observation,
    Relationship,
    ReviewAuditRecord,
    Source,
)
from backend.app.schemas.domain import (
    AmbiguousMatchOut,
    ClaimEvidenceOut,
    ClaimOut,
    DashboardSummaryOut,
    EntityDetailOut,
    EntitySummaryOut,
    EventOut,
    GraphEdgeOut,
    GraphNodeOut,
    GraphPayloadOut,
    ObservationOut,
    RelationshipOut,
    ReviewAuditOut,
    SearchResultsOut,
    SourceOut,
    TimelineEntryOut,
    VerificationSummaryOut,
)
from backend.app.verification.rules import SourceNode, resolve_source_lineage
from backend.app.verification.service import load_source_nodes

STATUS_PRIORITY = [
    VerificationStatus.CONTRADICTED.value,
    VerificationStatus.UNCERTAIN.value,
    VerificationStatus.UNREVIEWED.value,
    VerificationStatus.SUPPORTED.value,
    VerificationStatus.WITHDRAWN.value,
]


def build_source_out(
    source: Source,
    sources_by_id: dict[str, SourceNode],
    obs_count: int = 0,
) -> SourceOut:
    lineage = resolve_source_lineage(source.id, sources_by_id)
    return SourceOut(
        id=source.id,
        name=source.name,
        source_type=source.source_type,
        original_reference=source.original_reference,
        licence=source.licence,
        ingested_at=source.ingested_at,
        original_content_ref=source.original_content_ref,
        content_hash=source.content_hash,
        parent_source_id=source.parent_source_id,
        root_source_id=lineage.root_source_id,
        derivation_depth=lineage.derivation_depth,
        derivation_chain=lineage.chain,
        derivation_notes=source.derivation_notes,
        reliability_notes=source.reliability_notes,
        observation_count=obs_count,
    )


def build_claim_out(
    claim: Claim,
    entity_names: dict[str, str],
    sources_map: dict[str, Source],
    sources_nodes: dict[str, SourceNode],
    reviews_by_claim: dict[str, list[ReviewAuditRecord]],
) -> ClaimOut:
    supporting: list[ClaimEvidenceOut] = []
    contradicting: list[ClaimEvidenceOut] = []
    sup_roots: set[str] = set()
    con_roots: set[str] = set()

    for link in claim.evidence_links:
        obs = link.observation
        if obs is None:
            continue
        src = sources_map.get(obs.source_id)
        lineage = resolve_source_lineage(obs.source_id, sources_nodes)
        item = ClaimEvidenceOut(
            observation_id=obs.id,
            stance=link.stance,
            rationale=link.rationale,
            observed_at=obs.observed_at,
            ingested_at=obs.ingested_at,
            observed_property=obs.observed_property,
            observed_value=obs.observed_value,
            measurement_unit=obs.measurement_unit,
            source_id=obs.source_id,
            source_name=src.name if src else obs.source_id,
            source_type=src.source_type if src else "UNKNOWN",
            parent_source_id=src.parent_source_id if src else None,
            root_source_id=lineage.root_source_id,
            is_derived_source=lineage.derivation_depth > 0,
        )
        if link.stance == EvidenceStance.SUPPORTS.value:
            supporting.append(item)
            sup_roots.add(lineage.root_source_id)
        else:
            contradicting.append(item)
            con_roots.add(lineage.root_source_id)

    supporting.sort(key=lambda x: x.observed_at, reverse=True)
    contradicting.sort(key=lambda x: x.observed_at, reverse=True)

    reviews = [
        ReviewAuditOut.model_validate(r) for r in reviews_by_claim.get(claim.id, [])
    ]

    return ClaimOut(
        id=claim.id,
        subject_entity_id=claim.subject_entity_id,
        subject_entity_name=entity_names.get(claim.subject_entity_id),
        predicate=claim.predicate,
        object_value=claim.object_value,
        unit=claim.unit,
        is_unknown=claim.is_unknown,
        valid_from=claim.valid_from,
        valid_to=claim.valid_to,
        verification_status=claim.verification_status,
        origin_type=claim.origin_type,
        is_stale=claim.is_stale,
        version=claim.version,
        supersedes_claim_id=claim.supersedes_claim_id,
        explanation=claim.explanation,
        independent_support_count=len(sup_roots),
        independent_contradict_count=len(con_roots),
        supporting_evidence=supporting,
        contradicting_evidence=contradicting,
        review_history=reviews,
        created_at=claim.created_at,
        updated_at=claim.updated_at,
    )


def generate_entity_deterministic_summary(
    entity: Entity,
    claims: list[ClaimOut],
    observations_count: int,
    relationships_count: int,
) -> str:
    """Generate a deterministic, evidence-linked analytical summary without LLM inference."""
    active_claims = [
        c for c in claims if c.verification_status != VerificationStatus.WITHDRAWN.value
    ]
    contradicted = [
        c for c in active_claims if c.verification_status == VerificationStatus.CONTRADICTED.value
    ]
    supported = [
        c for c in active_claims if c.verification_status == VerificationStatus.SUPPORTED.value
    ]
    uncertain = [
        c
        for c in active_claims
        if c.verification_status
        in {VerificationStatus.UNCERTAIN.value, VerificationStatus.UNREVIEWED.value}
    ]

    coord_text = (
        f"({entity.centroid_lat:.4f}°N, {entity.centroid_lon:.4f}°E)"
        if entity.centroid_lat is not None and entity.centroid_lon is not None
        else "(non-geolocated)"
    )

    lines: list[str] = [
        (
            f"[SYNTHETIC WORLD MODEL BRIEF] {entity.name} [{entity.id}] is a {entity.entity_type} "
            f"located at {coord_text} with {observations_count} recorded observation(s), "
            f"{len(claims)} claim(s), and {relationships_count} structural relationship(s)."
        )
    ]

    if contradicted:
        items = "; ".join(
            f"{c.predicate}='{c.object_value}' [{c.id}, {len(c.supporting_evidence)} sup / {len(c.contradicting_evidence)} contra obs]"
            for c in contradicted[:3]
        )
        lines.append(
            f"UNRESOLVED CONTRADICTION ALERT: {len(contradicted)} conflicting claim(s) require "
            f"analyst review — {items}."
        )

    if supported:
        latest_by_pred: dict[str, ClaimOut] = {}
        for c in sorted(
            supported,
            key=lambda x: x.valid_from or x.created_at,
            reverse=True,
        ):
            latest_by_pred.setdefault(c.predicate, c)
        sup_items = ", ".join(
            f"{c.predicate}={c.object_value}{(' ' + c.unit) if c.unit else ''} "
            f"(ref {c.id}, {c.independent_support_count} independent root source(s))"
            for c in list(latest_by_pred.values())[:3]
        )
        lines.append(f"Verified / supported state: {sup_items}.")

    if uncertain:
        unc_items = ", ".join(
            f"{c.predicate}={c.object_value} [{c.verification_status}{', STALE' if c.is_stale else ''}, ref {c.id}]"
            for c in uncertain[:3]
        )
        lines.append(f"Uncertain / unreviewed items: {unc_items}.")

    return " ".join(lines)


def _derive_entity_primary_status(claims: list[Claim]) -> tuple[str, bool]:
    if not claims:
        return VerificationStatus.UNREVIEWED.value, False
    statuses = {c.verification_status for c in claims}
    has_contra = VerificationStatus.CONTRADICTED.value in statuses
    for candidate in STATUS_PRIORITY:
        if candidate in statuses:
            return candidate, has_contra
    return VerificationStatus.UNREVIEWED.value, has_contra


def list_entities_filtered(
    db: Session,
    *,
    entity_type: str | None = None,
    verification_status: str | None = None,
    source_id: str | None = None,
    search: str | None = None,
    observed_after: datetime | None = None,
    observed_before: datetime | None = None,
) -> list[EntitySummaryOut]:
    stmt = select(Entity).options(
        selectinload(Entity.claims),
        selectinload(Entity.observations),
    )
    if entity_type:
        stmt = stmt.where(Entity.entity_type == entity_type.upper())
    if search:
        pattern = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                Entity.name.ilike(pattern),
                Entity.id.ilike(pattern),
                Entity.description.ilike(pattern),
                Entity.canonical_key.ilike(pattern),
            )
        )

    entities = list(db.scalars(stmt.order_by(Entity.entity_type, Entity.name)).all())
    results: list[EntitySummaryOut] = []

    for ent in entities:
        obs_list = ent.observations
        if source_id and not any(o.source_id == source_id for o in obs_list):
            continue
        if observed_after and not any(o.observed_at >= observed_after for o in obs_list):
            continue
        if observed_before and not any(o.observed_at <= observed_before for o in obs_list):
            continue

        primary_status, has_contra = _derive_entity_primary_status(ent.claims)
        if verification_status:
            target_st = verification_status.upper()
            has_matching_claim = any(c.verification_status == target_st for c in ent.claims)
            if primary_status != target_st and not has_matching_claim:
                continue

        results.append(
            EntitySummaryOut(
                id=ent.id,
                canonical_key=ent.canonical_key,
                entity_type=ent.entity_type,
                name=ent.name,
                description=ent.description,
                aliases=list(ent.aliases_json or []),
                properties=dict(ent.properties_json or {}),
                geometry_geojson=ent.geometry_geojson,
                centroid_lat=ent.centroid_lat,
                centroid_lon=ent.centroid_lon,
                primary_verification_status=primary_status,
                has_contradiction=has_contra,
                claim_count=len(ent.claims),
                observation_count=len(obs_list),
                created_at=ent.created_at,
                updated_at=ent.updated_at,
            )
        )

    return results


def get_entity_detail(db: Session, entity_id: str) -> EntityDetailOut:
    ent = db.scalar(
        select(Entity)
        .where(Entity.id == entity_id)
        .options(
            selectinload(Entity.claims)
            .selectinload(Claim.evidence_links)
            .selectinload(ClaimEvidence.observation),
            selectinload(Entity.observations),
        )
    )
    if ent is None:
        raise LookupError(f"Entity '{entity_id}' not found.")

    all_entities = {e.id: e.name for e in db.scalars(select(Entity)).all()}
    sources_map = {s.id: s for s in db.scalars(select(Source)).all()}
    sources_nodes = load_source_nodes(db)

    claim_ids = [c.id for c in ent.claims]
    reviews_by_claim: dict[str, list[ReviewAuditRecord]] = {}
    if claim_ids:
        revs = db.scalars(
            select(ReviewAuditRecord)
            .where(
                ReviewAuditRecord.target_record_type == "CLAIM",
                ReviewAuditRecord.target_record_id.in_(claim_ids),
            )
            .order_by(ReviewAuditRecord.timestamp.desc())
        ).all()
        for r in revs:
            reviews_by_claim.setdefault(r.target_record_id, []).append(r)

    claims_out = [
        build_claim_out(c, all_entities, sources_map, sources_nodes, reviews_by_claim)
        for c in sorted(
            ent.claims,
            key=lambda x: (x.valid_from or x.created_at),
            reverse=True,
        )
    ]

    obs_out: list[ObservationOut] = []
    for o in sorted(ent.observations, key=lambda x: x.observed_at, reverse=True):
        lineage = resolve_source_lineage(o.source_id, sources_nodes)
        src = sources_map.get(o.source_id)
        obs_out.append(
            ObservationOut(
                id=o.id,
                entity_id=o.entity_id,
                entity_name=ent.name,
                source_id=o.source_id,
                source_name=src.name if src else o.source_id,
                root_source_id=lineage.root_source_id,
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
        )

    rels = db.scalars(
        select(Relationship)
        .where(
            or_(
                Relationship.source_entity_id == entity_id,
                Relationship.target_entity_id == entity_id,
            )
        )
        .options(selectinload(Relationship.evidence_links))
    ).all()
    rels_out = [
        RelationshipOut(
            id=r.id,
            source_entity_id=r.source_entity_id,
            source_entity_name=all_entities.get(r.source_entity_id),
            target_entity_id=r.target_entity_id,
            target_entity_name=all_entities.get(r.target_entity_id),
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

    ev_ids = db.scalars(
        select(EventEntity.event_id).where(EventEntity.entity_id == entity_id)
    ).all()
    events_out = list_events_out(db, event_ids=list(ev_ids)) if ev_ids else []

    primary_status, has_contra = _derive_entity_primary_status(ent.claims)
    summary_text = generate_entity_deterministic_summary(
        ent, claims_out, len(obs_out), len(rels_out)
    )

    return EntityDetailOut(
        id=ent.id,
        canonical_key=ent.canonical_key,
        entity_type=ent.entity_type,
        name=ent.name,
        description=ent.description,
        aliases=list(ent.aliases_json or []),
        properties=dict(ent.properties_json or {}),
        geometry_geojson=ent.geometry_geojson,
        centroid_lat=ent.centroid_lat,
        centroid_lon=ent.centroid_lon,
        primary_verification_status=primary_status,
        has_contradiction=has_contra,
        claim_count=len(claims_out),
        observation_count=len(obs_out),
        created_at=ent.created_at,
        updated_at=ent.updated_at,
        deterministic_summary=summary_text,
        claims=claims_out,
        observations=obs_out,
        relationships=rels_out,
        events=events_out,
    )


def list_events_out(db: Session, event_ids: list[str] | None = None) -> list[EventOut]:
    stmt = (
        select(Event)
        .options(
            selectinload(Event.entity_links),
            selectinload(Event.evidence_links),
        )
        .order_by(Event.start_time.desc())
    )
    if event_ids is not None:
        if not event_ids:
            return []
        stmt = stmt.where(Event.id.in_(event_ids))

    entity_names = {e.id: e.name for e in db.scalars(select(Entity)).all()}
    events = db.scalars(stmt).all()
    return [
        EventOut(
            id=ev.id,
            event_type=ev.event_type,
            title=ev.title,
            description=ev.description,
            start_time=ev.start_time,
            end_time=ev.end_time,
            geometry_geojson=ev.geometry_geojson,
            latitude=ev.latitude,
            longitude=ev.longitude,
            verification_status=ev.verification_status,
            entity_ids=[el.entity_id for el in ev.entity_links],
            entity_names=[entity_names.get(el.entity_id, el.entity_id) for el in ev.entity_links],
            source_ids=sorted({evl.source_id for evl in ev.evidence_links}),
            observation_ids=[
                evl.observation_id for evl in ev.evidence_links if evl.observation_id
            ],
            created_at=ev.created_at,
        )
        for ev in events
    ]


def build_knowledge_graph(
    db: Session,
    *,
    focus_entity_id: str | None = None,
    include_sources: bool = True,
    include_claims: bool = True,
    verification_status: str | None = None,
) -> GraphPayloadOut:
    """Build Cytoscape-ready knowledge graph directly from World Model entities, claims, and sources."""
    nodes: dict[str, GraphNodeOut] = {}
    edges: dict[str, GraphEdgeOut] = {}

    entities = {e.id: e for e in db.scalars(select(Entity).options(selectinload(Entity.claims))).all()}
    relationships = list(
        db.scalars(select(Relationship).options(selectinload(Relationship.evidence_links))).all()
    )
    sources = {s.id: s for s in db.scalars(select(Source)).all()}
    claims = list(
        db.scalars(
            select(Claim).options(
                selectinload(Claim.evidence_links).selectinload(ClaimEvidence.observation)
            )
        ).all()
    )

    allowed_entity_ids: set[str] = set(entities.keys())
    if focus_entity_id and focus_entity_id in entities:
        allowed_entity_ids = {focus_entity_id}
        for r in relationships:
            if r.source_entity_id == focus_entity_id:
                allowed_entity_ids.add(r.target_entity_id)
            elif r.target_entity_id == focus_entity_id:
                allowed_entity_ids.add(r.source_entity_id)

    for eid in sorted(allowed_entity_ids):
        ent = entities[eid]
        p_status, has_contra = _derive_entity_primary_status(ent.claims)
        if (
            verification_status
            and p_status != verification_status.upper()
            and eid != focus_entity_id
        ):
            continue
        node_key = f"ent:{ent.id}"
        nodes[node_key] = GraphNodeOut(
            id=node_key,
            node_kind="ENTITY",
            label=ent.name,
            sub_type=ent.entity_type,
            verification_status=p_status,
            entity_id=ent.id,
            metadata={
                "record_id": ent.id,
                "has_contradiction": has_contra,
                "lat": ent.centroid_lat,
                "lon": ent.centroid_lon,
            },
        )

    for rel in relationships:
        src_k = f"ent:{rel.source_entity_id}"
        tgt_k = f"ent:{rel.target_entity_id}"
        if src_k in nodes and tgt_k in nodes:
            edge_key = f"rel:{rel.id}"
            edges[edge_key] = GraphEdgeOut(
                id=edge_key,
                source=src_k,
                target=tgt_k,
                edge_kind="RELATIONSHIP",
                label=rel.relationship_type,
                metadata={"record_id": rel.id, "description": rel.description},
            )

    referenced_source_ids: set[str] = set()
    if include_claims:
        for clm in claims:
            ent_key = f"ent:{clm.subject_entity_id}"
            if ent_key not in nodes:
                continue
            if verification_status and clm.verification_status != verification_status.upper():
                continue

            clm_key = f"clm:{clm.id}"
            val_display = f"{clm.object_value}{(' ' + clm.unit) if clm.unit else ''}"
            nodes[clm_key] = GraphNodeOut(
                id=clm_key,
                node_kind="CLAIM",
                label=f"{clm.predicate}: {val_display}",
                sub_type=clm.predicate,
                verification_status=clm.verification_status,
                entity_id=clm.subject_entity_id,
                metadata={
                    "record_id": clm.id,
                    "predicate": clm.predicate,
                    "object_value": clm.object_value,
                    "is_stale": clm.is_stale,
                    "version": clm.version,
                },
            )
            edges[f"subj:{clm.id}"] = GraphEdgeOut(
                id=f"subj:{clm.id}",
                source=ent_key,
                target=clm_key,
                edge_kind="SUBJECT_OF",
                label="HAS_CLAIM",
                metadata={"claim_id": clm.id},
            )

            if include_sources:
                for ev_link in clm.evidence_links:
                    if ev_link.observation is None:
                        continue
                    sid = ev_link.observation.source_id
                    referenced_source_ids.add(sid)
                    edge_kind = (
                        "EVIDENCE_SUPPORTS"
                        if ev_link.stance == EvidenceStance.SUPPORTS.value
                        else "EVIDENCE_CONTRADICTS"
                    )
                    e_id = f"ev:{clm.id}:{sid}:{ev_link.stance}"
                    edges[e_id] = GraphEdgeOut(
                        id=e_id,
                        source=f"src:{sid}",
                        target=clm_key,
                        edge_kind=edge_kind,
                        label=ev_link.stance,
                        metadata={
                            "observation_id": ev_link.observation_id,
                            "source_id": sid,
                        },
                    )

    if include_sources:
        # Expand derivation ancestors for every referenced source so lineage chains are visible!
        queue = list(referenced_source_ids) if focus_entity_id else list(sources.keys())
        expanded_sources: set[str] = set()
        while queue:
            curr = queue.pop()
            if curr in expanded_sources or curr not in sources:
                continue
            expanded_sources.add(curr)
            parent = sources[curr].parent_source_id
            if parent and parent in sources:
                queue.append(parent)

        for sid in sorted(expanded_sources):
            src = sources[sid]
            s_key = f"src:{src.id}"
            nodes[s_key] = GraphNodeOut(
                id=s_key,
                node_kind="SOURCE",
                label=src.name,
                sub_type=src.source_type,
                verification_status=None,
                entity_id=None,
                metadata={
                    "record_id": src.id,
                    "parent_source_id": src.parent_source_id,
                    "is_derived": src.parent_source_id is not None,
                },
            )
        for sid in sorted(expanded_sources):
            src = sources[sid]
            if src.parent_source_id and src.parent_source_id in expanded_sources:
                d_key = f"deriv:{src.id}->{src.parent_source_id}"
                edges[d_key] = GraphEdgeOut(
                    id=d_key,
                    source=f"src:{src.id}",
                    target=f"src:{src.parent_source_id}",
                    edge_kind="DERIVED_FROM",
                    label="DERIVED_FROM",
                    metadata={"notes": src.derivation_notes},
                )

    # Prune edges whose endpoints were filtered out
    valid_edges = [
        e for e in edges.values() if e.source in nodes and e.target in nodes
    ]
    return GraphPayloadOut(nodes=list(nodes.values()), edges=valid_edges)


def build_timeline_entries(
    db: Session,
    *,
    entry_kind: str | None = None,
    entity_id: str | None = None,
    source_id: str | None = None,
    sort_by: str = "observed",  # "observed" | "ingested"
    limit: int = 200,
) -> list[TimelineEntryOut]:
    """Assemble chronological entries across Observations, Events, Claims, and Human Reviews."""
    entity_names = {e.id: e.name for e in db.scalars(select(Entity)).all()}
    source_names = {s.id: s.name for s in db.scalars(select(Source)).all()}
    entries: list[TimelineEntryOut] = []

    want_kind = entry_kind.upper() if entry_kind else None

    if want_kind in {None, TimelineEntryKind.OBSERVATION.value}:
        obs_stmt = select(Observation)
        if entity_id:
            obs_stmt = obs_stmt.where(Observation.entity_id == entity_id)
        if source_id:
            obs_stmt = obs_stmt.where(Observation.source_id == source_id)
        for o in db.scalars(obs_stmt).all():
            unit_str = f" {o.measurement_unit}" if o.measurement_unit else ""
            raw_note = (
                f" (normalised from '{o.raw_value} {o.raw_unit or ''}'.strip())"
                if o.raw_unit and o.raw_unit != o.measurement_unit
                else ""
            )
            entries.append(
                TimelineEntryOut(
                    id=f"tl-obs-{o.id}",
                    entry_kind=TimelineEntryKind.OBSERVATION.value,
                    primary_time=o.ingested_at if sort_by == "ingested" else o.observed_at,
                    observed_at=o.observed_at,
                    ingested_at=o.ingested_at,
                    title=f"Observation: {o.observed_property} = {o.observed_value}{unit_str}",
                    summary=(
                        f"{source_names.get(o.source_id, o.source_id)} reported "
                        f"{o.observed_property}={o.observed_value}{unit_str} on "
                        f"{entity_names.get(o.entity_id, o.entity_id)}{raw_note}."
                    ),
                    verification_status=None,
                    entity_id=o.entity_id,
                    entity_name=entity_names.get(o.entity_id),
                    source_id=o.source_id,
                    source_name=source_names.get(o.source_id),
                    claim_id=None,
                    record_id=o.id,
                )
            )

    if want_kind in {None, TimelineEntryKind.EVENT.value}:
        for ev in list_events_out(db):
            if entity_id and entity_id not in ev.entity_ids:
                continue
            if source_id and source_id not in ev.source_ids:
                continue
            first_ent = ev.entity_ids[0] if ev.entity_ids else None
            first_src = ev.source_ids[0] if ev.source_ids else None
            entries.append(
                TimelineEntryOut(
                    id=f"tl-ev-{ev.id}",
                    entry_kind=TimelineEntryKind.EVENT.value,
                    primary_time=ev.created_at if sort_by == "ingested" else ev.start_time,
                    observed_at=ev.start_time,
                    ingested_at=ev.created_at,
                    title=f"Event [{ev.event_type}]: {ev.title}",
                    summary=ev.description,
                    verification_status=str(ev.verification_status),
                    entity_id=first_ent,
                    entity_name=entity_names.get(first_ent) if first_ent else None,
                    source_id=first_src,
                    source_name=source_names.get(first_src) if first_src else None,
                    claim_id=None,
                    record_id=ev.id,
                )
            )

    if want_kind in {
        None,
        TimelineEntryKind.CLAIM_UPDATE.value,
        TimelineEntryKind.VERIFICATION_CHANGE.value,
    }:
        clm_stmt = select(Claim).options(
            selectinload(Claim.evidence_links).selectinload(ClaimEvidence.observation)
        )
        if entity_id:
            clm_stmt = clm_stmt.where(Claim.subject_entity_id == entity_id)
        for c in db.scalars(clm_stmt).all():
            sup_sources = [
                el.observation.source_id
                for el in c.evidence_links
                if el.observation and el.stance == EvidenceStance.SUPPORTS.value
            ]
            if source_id and source_id not in sup_sources:
                continue
            first_src = sup_sources[0] if sup_sources else None
            obs_dt = c.valid_from or c.created_at
            kind_val = (
                TimelineEntryKind.VERIFICATION_CHANGE.value
                if c.verification_status
                in {VerificationStatus.CONTRADICTED.value, VerificationStatus.WITHDRAWN.value}
                else TimelineEntryKind.CLAIM_UPDATE.value
            )
            if want_kind and kind_val != want_kind:
                continue
            entries.append(
                TimelineEntryOut(
                    id=f"tl-clm-{c.id}-v{c.version}",
                    entry_kind=kind_val,
                    primary_time=c.updated_at if sort_by == "ingested" else obs_dt,
                    observed_at=obs_dt,
                    ingested_at=c.updated_at,
                    title=(
                        f"Claim [{c.verification_status}]: {entity_names.get(c.subject_entity_id, c.subject_entity_id)} "
                        f"· {c.predicate} = {c.object_value}"
                    ),
                    summary=c.explanation,
                    verification_status=c.verification_status,
                    entity_id=c.subject_entity_id,
                    entity_name=entity_names.get(c.subject_entity_id),
                    source_id=first_src,
                    source_name=source_names.get(first_src) if first_src else None,
                    claim_id=c.id,
                    record_id=c.id,
                )
            )

    if want_kind in {None, TimelineEntryKind.HUMAN_REVIEW.value} and not source_id:
        claims_map = {c.id: c for c in db.scalars(select(Claim)).all()}
        for rev in db.scalars(select(ReviewAuditRecord)).all():
            linked_claim = claims_map.get(rev.target_record_id)
            linked_ent_id = linked_claim.subject_entity_id if linked_claim else None
            if entity_id and linked_ent_id != entity_id:
                continue
            prev_st = rev.previous_state_json.get(
                "verification_status", rev.previous_state_json.get("resolution_status", "N/A")
            )
            new_st = rev.new_state_json.get(
                "verification_status", rev.new_state_json.get("resolution_status", "N/A")
            )
            entries.append(
                TimelineEntryOut(
                    id=f"tl-rev-{rev.id}",
                    entry_kind=TimelineEntryKind.HUMAN_REVIEW.value,
                    primary_time=rev.timestamp,
                    observed_at=rev.timestamp,
                    ingested_at=rev.timestamp,
                    title=f"Human Review ({rev.actor}): {rev.target_record_id} [{prev_st} -> {new_st}]",
                    summary=rev.reason,
                    verification_status=str(new_st),
                    entity_id=linked_ent_id,
                    entity_name=entity_names.get(linked_ent_id) if linked_ent_id else None,
                    source_id=None,
                    source_name=None,
                    claim_id=linked_claim.id if linked_claim else None,
                    record_id=rev.id,
                )
            )

    entries.sort(key=lambda x: x.primary_time, reverse=True)
    return entries[:limit]


def list_all_claims_out(
    db: Session,
    *,
    verification_status: str | None = None,
    entity_id: str | None = None,
    stale_only: bool = False,
) -> list[ClaimOut]:
    stmt = select(Claim).options(
        selectinload(Claim.evidence_links).selectinload(ClaimEvidence.observation)
    )
    if verification_status:
        stmt = stmt.where(Claim.verification_status == verification_status.upper())
    if entity_id:
        stmt = stmt.where(Claim.subject_entity_id == entity_id)
    if stale_only:
        stmt = stmt.where(Claim.is_stale.is_(True))

    claims = list(db.scalars(stmt.order_by(Claim.updated_at.desc())).all())
    entity_names = {e.id: e.name for e in db.scalars(select(Entity)).all()}
    sources_map = {s.id: s for s in db.scalars(select(Source)).all()}
    sources_nodes = load_source_nodes(db)

    reviews_by_claim: dict[str, list[ReviewAuditRecord]] = {}
    for rev in db.scalars(
        select(ReviewAuditRecord)
        .where(ReviewAuditRecord.target_record_type == "CLAIM")
        .order_by(ReviewAuditRecord.timestamp.desc())
    ).all():
        reviews_by_claim.setdefault(rev.target_record_id, []).append(rev)

    return [
        build_claim_out(c, entity_names, sources_map, sources_nodes, reviews_by_claim)
        for c in claims
    ]


def build_verification_workspace_summary(db: Session) -> VerificationSummaryOut:
    all_claims = list_all_claims_out(db)
    counts = Counter(str(c.verification_status) for c in all_claims)
    for st in VerificationStatus:
        counts.setdefault(st.value, 0)

    contradictions = [
        c for c in all_claims if c.verification_status == VerificationStatus.CONTRADICTED.value
    ]
    uncertain = [
        c for c in all_claims if c.verification_status == VerificationStatus.UNCERTAIN.value
    ]
    unreviewed = [
        c for c in all_claims if c.verification_status == VerificationStatus.UNREVIEWED.value
    ]

    derived_count = (
        db.scalar(select(func.count()).select_from(Source).where(Source.parent_source_id.is_not(None)))
        or 0
    )

    entity_names = {e.id: e.name for e in db.scalars(select(Entity)).all()}
    amb_rows = db.scalars(
        select(AmbiguousEntityMatch).order_by(AmbiguousEntityMatch.created_at.desc())
    ).all()
    amb_out = [
        AmbiguousMatchOut(
            id=a.id,
            source_id=a.source_id,
            raw_entity_name=a.raw_entity_name,
            entity_type_hint=a.entity_type_hint,
            latitude=a.latitude,
            longitude=a.longitude,
            candidate_entity_ids=list(a.candidate_entity_ids_json or []),
            candidate_entity_names=[
                entity_names.get(cid, cid) for cid in (a.candidate_entity_ids_json or [])
            ],
            raw_payload_json=dict(a.raw_payload_json or {}),
            match_reason=a.match_reason,
            resolution_status=a.resolution_status,
            resolved_entity_id=a.resolved_entity_id,
            created_at=a.created_at,
            updated_at=a.updated_at,
        )
        for a in amb_rows
    ]

    reviews = [
        ReviewAuditOut.model_validate(r)
        for r in db.scalars(
            select(ReviewAuditRecord).order_by(ReviewAuditRecord.timestamp.desc()).limit(30)
        ).all()
    ]

    return VerificationSummaryOut(
        status_counts=dict(counts),
        unresolved_contradictions=contradictions,
        uncertain_or_stale_claims=uncertain,
        unreviewed_claims=unreviewed,
        derived_source_links_count=int(derived_count),
        ambiguous_entity_matches=amb_out,
        recent_reviews=reviews,
    )


def global_search(db: Session, query: str) -> SearchResultsOut:
    q = query.strip()
    if not q:
        return SearchResultsOut(query="", entities=[], claims=[], sources=[], events=[])

    entities = list_entities_filtered(db, search=q)[:20]
    q_lower = q.lower()

    all_claims = list_all_claims_out(db)
    matched_claims = [
        c
        for c in all_claims
        if q_lower in c.id.lower()
        or q_lower in c.predicate.lower()
        or q_lower in c.object_value.lower()
        or q_lower in (c.subject_entity_name or "").lower()
        or q_lower in c.explanation.lower()
    ][:20]

    sources_nodes = load_source_nodes(db)
    obs_counts = dict(
        db.execute(
            select(Observation.source_id, func.count(Observation.id)).group_by(Observation.source_id)
        ).all()
    )
    matched_sources = [
        build_source_out(s, sources_nodes, int(obs_counts.get(s.id, 0)))
        for s in db.scalars(
            select(Source).where(
                or_(
                    Source.name.ilike(f"%{q}%"),
                    Source.id.ilike(f"%{q}%"),
                    Source.source_type.ilike(f"%{q}%"),
                    Source.original_reference.ilike(f"%{q}%"),
                )
            )
        ).all()
    ][:20]

    matched_events = [
        ev
        for ev in list_events_out(db)
        if q_lower in ev.title.lower()
        or q_lower in ev.description.lower()
        or q_lower in str(ev.event_type).lower()
        or q_lower in ev.id.lower()
    ][:20]

    return SearchResultsOut(
        query=q,
        entities=entities,
        claims=matched_claims,
        sources=matched_sources,
        events=matched_events,
    )


def build_dashboard_summary(db: Session) -> DashboardSummaryOut:
    """Compute live dashboard metrics strictly from database records (zero hardcoded counts)."""
    settings = get_settings()

    entities_count = db.scalar(select(func.count()).select_from(Entity)) or 0
    sources_count = db.scalar(select(func.count()).select_from(Source)) or 0
    observations_count = db.scalar(select(func.count()).select_from(Observation)) or 0
    claims_count = db.scalar(select(func.count()).select_from(Claim)) or 0
    relationships_count = db.scalar(select(func.count()).select_from(Relationship)) or 0
    events_count = db.scalar(select(func.count()).select_from(Event)) or 0
    reviews_count = db.scalar(select(func.count()).select_from(ReviewAuditRecord)) or 0

    ent_by_type = dict(
        db.execute(
            select(Entity.entity_type, func.count(Entity.id)).group_by(Entity.entity_type)
        ).all()
    )
    src_by_type = dict(
        db.execute(
            select(Source.source_type, func.count(Source.id)).group_by(Source.source_type)
        ).all()
    )

    ver_summary = build_verification_workspace_summary(db)
    stale_count = (
        db.scalar(select(func.count()).select_from(Claim).where(Claim.is_stale.is_(True))) or 0
    )
    pending_amb = sum(
        1
        for a in ver_summary.ambiguous_entity_matches
        if a.resolution_status == AmbiguousMatchStatus.PENDING_REVIEW.value
    )

    events = list_events_out(db)[:6]
    recent_tl = build_timeline_entries(db, limit=10)

    brief = (
        f"[SYNTHETIC DEMONSTRATION — Municipality of Valderen-aan-de-Demer] "
        f"World Model tracks {entities_count} infrastructure/hydrological entities across "
        f"{sources_count} registered sources ({ver_summary.derived_source_links_count} derived/secondary) "
        f"and {observations_count} normalised observations. "
        f"Verification Engine identifies {len(ver_summary.unresolved_contradictions)} unresolved "
        f"contradicted claim(s), {stale_count} stale sensor/status claim(s), and {pending_amb} "
        f"ambiguous entity reference(s) awaiting human review."
    )

    return DashboardSummaryOut(
        scenario_name="2026 Valderen-aan-de-Demer High-Water Exercise (Fictional Civilian Basin)",
        synthetic_notice="SYNTHETIC NON-PERSONAL DEMONSTRATION DATA — NOT LIVE OPERATIONAL INTELLIGENCE",
        reference_time_utc=settings.reference_time_utc,
        totals={
            "entities": int(entities_count),
            "sources": int(sources_count),
            "observations": int(observations_count),
            "claims": int(claims_count),
            "relationships": int(relationships_count),
            "events": int(events_count),
            "reviews": int(reviews_count),
        },
        entities_by_type={str(k): int(v) for k, v in ent_by_type.items()},
        sources_by_type={str(k): int(v) for k, v in src_by_type.items()},
        claims_by_status=ver_summary.status_counts,
        contradicted_claims_count=len(ver_summary.unresolved_contradictions),
        stale_claims_count=int(stale_count),
        pending_ambiguous_matches_count=pending_amb,
        derived_sources_count=ver_summary.derived_source_links_count,
        situation_brief=brief,
        priority_contradictions=ver_summary.unresolved_contradictions[:6],
        recent_events=events,
        recent_changes=recent_tl,
    )
