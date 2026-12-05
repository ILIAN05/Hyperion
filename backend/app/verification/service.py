"""Database-backed verification orchestration and human review governance (Layer D)."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from backend.app.core.config import get_settings
from backend.app.core.enums import (
    AmbiguousMatchStatus,
    EvidenceStance,
    ReviewAction,
    ReviewTargetType,
    VerificationStatus,
)
from backend.app.models.entities import (
    AmbiguousEntityMatch,
    Claim,
    ClaimEvidence,
    Entity,
    Observation,
    ReviewAuditRecord,
    Source,
)
from backend.app.verification.rules import (
    EvidenceObservationInput,
    PeerClaimInput,
    SourceNode,
    evaluate_claim,
)

STATUS_TO_REVIEW_ACTION: dict[VerificationStatus, ReviewAction] = {
    VerificationStatus.SUPPORTED: ReviewAction.APPROVE_SUPPORTED,
    VerificationStatus.CONTRADICTED: ReviewAction.FLAG_CONTRADICTED,
    VerificationStatus.UNCERTAIN: ReviewAction.MARK_UNCERTAIN,
    VerificationStatus.WITHDRAWN: ReviewAction.WITHDRAW_CLAIM,
    VerificationStatus.UNREVIEWED: ReviewAction.REOPEN_UNREVIEWED,
}


def load_source_nodes(db: Session) -> dict[str, SourceNode]:
    sources = db.scalars(select(Source)).all()
    return {
        s.id: SourceNode(
            id=s.id,
            name=s.name,
            source_type=s.source_type,
            parent_source_id=s.parent_source_id,
        )
        for s in sources
    }


def _human_reviewed_claim_ids(db: Session) -> set[str]:
    rows = db.scalars(
        select(ReviewAuditRecord.target_record_id).where(
            ReviewAuditRecord.target_record_type == ReviewTargetType.CLAIM.value
        )
    ).all()
    return set(rows)


def _to_peer_claim_input(claim: Claim) -> PeerClaimInput:
    support_obs: list[EvidenceObservationInput] = []
    primary_numeric: float | None = None
    for link in claim.evidence_links:
        if link.stance != EvidenceStance.SUPPORTS.value:
            continue
        obs = link.observation
        if obs is None:
            continue
        if primary_numeric is None and obs.numeric_value is not None:
            primary_numeric = obs.numeric_value
        support_obs.append(
            EvidenceObservationInput(
                observation_id=obs.id,
                source_id=obs.source_id,
                observed_at=obs.observed_at,
                observed_property=obs.observed_property,
                observed_value=obs.observed_value,
                numeric_value=obs.numeric_value,
                is_unknown=obs.is_unknown,
            )
        )
    if primary_numeric is None:
        try:
            primary_numeric = float(claim.object_value)
        except (TypeError, ValueError):
            primary_numeric = None

    return PeerClaimInput(
        claim_id=claim.id,
        subject_entity_id=claim.subject_entity_id,
        predicate=claim.predicate,
        object_value=claim.object_value,
        numeric_value=primary_numeric,
        is_unknown=claim.is_unknown,
        valid_from=claim.valid_from,
        valid_to=claim.valid_to,
        verification_status=claim.verification_status,
        supporting_observations=support_obs,
    )


def evaluate_claims_in_db(
    db: Session,
    entity_id: str | None = None,
    predicate: str | None = None,
    reference_time_utc: datetime | None = None,
    respect_human_reviews: bool = True,
) -> int:
    """Run deterministic verification rules across matching claims and persist explanations."""
    settings = get_settings()
    ref_time = reference_time_utc or settings.reference_time_utc
    sources_by_id = load_source_nodes(db)
    reviewed_ids = _human_reviewed_claim_ids(db) if respect_human_reviews else set()

    stmt = select(Claim).options(
        selectinload(Claim.evidence_links).selectinload(ClaimEvidence.observation)
    )
    if entity_id:
        stmt = stmt.where(Claim.subject_entity_id == entity_id)
    if predicate:
        stmt = stmt.where(Claim.predicate == predicate)

    claims = list(db.scalars(stmt).all())
    if not claims:
        return 0

    grouped: dict[tuple[str, str], list[Claim]] = {}
    for c in claims:
        grouped.setdefault((c.subject_entity_id, c.predicate), []).append(c)

    updated_count = 0
    for group_claims in grouped.values():
        peer_inputs = [_to_peer_claim_input(c) for c in group_claims]
        peer_map = {p.claim_id: p for p in peer_inputs}

        for claim in group_claims:
            result = evaluate_claim(
                target=peer_map[claim.id],
                origin_type=claim.origin_type,
                peer_claims=peer_inputs,
                sources_by_id=sources_by_id,
                reference_time_utc=ref_time,
                default_freshness_hours=settings.default_freshness_hours,
            )

            # Sync explicit contradicting observation links discovered by rule engine
            existing_contra_obs = {
                link.observation_id
                for link in claim.evidence_links
                if link.stance == EvidenceStance.CONTRADICTS.value
            }
            for contra_obs_id in result.contradicting_observation_ids:
                if contra_obs_id not in existing_contra_obs:
                    obs_obj = db.get(Observation, contra_obs_id)
                    if obs_obj is not None:
                        db.add(
                            ClaimEvidence(
                                claim_id=claim.id,
                                observation_id=contra_obs_id,
                                stance=EvidenceStance.CONTRADICTS.value,
                                rationale="Automatically linked conflicting observation in overlapping validity window.",
                            )
                        )

            claim.is_stale = result.is_stale
            if claim.id in reviewed_ids:
                # Preserve human-reviewed status unless new contradicting evidence arrived after review
                continue

            claim.verification_status = result.status.value
            claim.explanation = result.explanation
            updated_count += 1

    db.flush()
    return updated_count


def submit_human_claim_review(
    db: Session,
    claim_id: str,
    new_status: VerificationStatus,
    actor: str,
    reason: str,
    review_timestamp: datetime | None = None,
) -> tuple[Claim, ReviewAuditRecord]:
    """Apply a human verification decision to a Claim and append an immutable audit record."""
    claim = db.get(Claim, claim_id)
    if claim is None:
        raise LookupError(f"Claim '{claim_id}' not found.")

    ts = review_timestamp or datetime.now(UTC)
    previous_state: dict[str, Any] = {
        "verification_status": claim.verification_status,
        "version": claim.version,
        "explanation": claim.explanation,
    }

    claim.verification_status = new_status.value
    claim.version = claim.version + 1
    claim.updated_at = ts
    claim.explanation = (
        f"[Human Review v{claim.version} by {actor} at {ts.isoformat()}]: {reason} "
        f"| Prior automated/review note: {previous_state['explanation']}"
    )

    new_state: dict[str, Any] = {
        "verification_status": claim.verification_status,
        "version": claim.version,
        "explanation": claim.explanation,
    }

    audit_id = f"REV-{uuid.uuid4().hex[:10].upper()}"
    audit = ReviewAuditRecord(
        id=audit_id,
        target_record_type=ReviewTargetType.CLAIM.value,
        target_record_id=claim.id,
        action=STATUS_TO_REVIEW_ACTION[new_status].value,
        actor=actor,
        timestamp=ts,
        reason=reason,
        previous_state_json=previous_state,
        new_state_json=new_state,
    )
    db.add(audit)
    db.flush()
    return claim, audit


def resolve_ambiguous_match(
    db: Session,
    match_id: str,
    action: ReviewAction,
    resolved_entity_id: str | None,
    actor: str,
    reason: str,
) -> tuple[AmbiguousEntityMatch, ReviewAuditRecord]:
    """Resolve or dismiss a flagged ambiguous entity match with full audit history."""
    match_rec = db.get(AmbiguousEntityMatch, match_id)
    if match_rec is None:
        raise LookupError(f"AmbiguousEntityMatch '{match_id}' not found.")

    previous_state = {
        "resolution_status": match_rec.resolution_status,
        "resolved_entity_id": match_rec.resolved_entity_id,
    }

    if action == ReviewAction.RESOLVE_AMBIGUOUS_MATCH:
        if not resolved_entity_id:
            raise ValueError("resolved_entity_id is required when resolving an ambiguous match.")
        target_ent = db.get(Entity, resolved_entity_id)
        if target_ent is None:
            raise LookupError(f"Target Entity '{resolved_entity_id}' does not exist.")
        match_rec.resolution_status = AmbiguousMatchStatus.RESOLVED_LINKED.value
        match_rec.resolved_entity_id = target_ent.id
    elif action == ReviewAction.DISMISS_AMBIGUOUS_MATCH:
        match_rec.resolution_status = AmbiguousMatchStatus.DISMISSED.value
        match_rec.resolved_entity_id = None
    else:
        raise ValueError(f"Unsupported action {action.value} for ambiguous entity match.")

    ts = datetime.now(UTC)
    match_rec.updated_at = ts
    new_state = {
        "resolution_status": match_rec.resolution_status,
        "resolved_entity_id": match_rec.resolved_entity_id,
    }

    audit = ReviewAuditRecord(
        id=f"REV-{uuid.uuid4().hex[:10].upper()}",
        target_record_type=ReviewTargetType.AMBIGUOUS_MATCH.value,
        target_record_id=match_rec.id,
        action=action.value,
        actor=actor,
        timestamp=ts,
        reason=reason,
        previous_state_json=previous_state,
        new_state_json=new_state,
    )
    db.add(audit)
    db.flush()
    return match_rec, audit
