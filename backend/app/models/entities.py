"""SQLAlchemy 2.0 relational schema implementing the Core Information Model (Section 7).

All tables enforce explicit primary keys, foreign keys, uniqueness rules, and check
constraints. Historical claims and review records are preserved without silent overwrite.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.core.database import Base
from backend.app.core.enums import (
    AmbiguousMatchStatus,
    ClaimOriginType,
    EvidenceStance,
    VerificationStatus,
)


def _utc_now() -> datetime:
    return datetime.now(UTC)


class Source(Base):
    """Information source with provenance, licence, SHA-256 content digest, and derivation link."""

    __tablename__ = "sources"
    __table_args__ = (
        CheckConstraint("length(trim(name)) > 0", name="ck_sources_name_nonempty"),
        CheckConstraint(
            "parent_source_id IS NULL OR parent_source_id != id",
            name="ck_sources_no_self_parent",
        ),
        Index("ix_sources_source_type", "source_type"),
        Index("ix_sources_parent_source_id", "parent_source_id"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    source_type: Mapped[str] = mapped_column(String(64), nullable=False)
    original_reference: Mapped[str] = mapped_column(String(512), nullable=False)
    licence: Mapped[str | None] = mapped_column(String(255), nullable=True)
    ingested_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now
    )
    original_content_ref: Mapped[str | None] = mapped_column(Text, nullable=True)
    content_hash: Mapped[str | None] = mapped_column(String(64), nullable=True, unique=True)
    parent_source_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("sources.id", ondelete="RESTRICT"), nullable=True
    )
    derivation_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    reliability_notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    parent_source: Mapped[Source | None] = relationship(
        "Source", remote_side=[id], back_populates="derived_sources"
    )
    derived_sources: Mapped[list[Source]] = relationship("Source", back_populates="parent_source")
    observations: Mapped[list[Observation]] = relationship(
        "Observation", back_populates="source", cascade="all, delete-orphan"
    )


class Entity(Base):
    """Real-world object or geographical feature distinct from observations/claims about it."""

    __tablename__ = "entities"
    __table_args__ = (
        CheckConstraint("length(trim(name)) > 0", name="ck_entities_name_nonempty"),
        CheckConstraint(
            "centroid_lat IS NULL OR (centroid_lat >= -90.0 AND centroid_lat <= 90.0)",
            name="ck_entities_valid_lat",
        ),
        CheckConstraint(
            "centroid_lon IS NULL OR (centroid_lon >= -180.0 AND centroid_lon <= 180.0)",
            name="ck_entities_valid_lon",
        ),
        Index("ix_entities_entity_type", "entity_type"),
        Index("ix_entities_centroid", "centroid_lat", "centroid_lon"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    canonical_key: Mapped[str] = mapped_column(String(160), nullable=False, unique=True)
    entity_type: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    aliases_json: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    properties_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    geometry_geojson: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    centroid_lat: Mapped[float | None] = mapped_column(Float, nullable=True)
    centroid_lon: Mapped[float | None] = mapped_column(Float, nullable=True)
    bbox_min_lat: Mapped[float | None] = mapped_column(Float, nullable=True)
    bbox_min_lon: Mapped[float | None] = mapped_column(Float, nullable=True)
    bbox_max_lat: Mapped[float | None] = mapped_column(Float, nullable=True)
    bbox_max_lon: Mapped[float | None] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now, onupdate=_utc_now
    )

    observations: Mapped[list[Observation]] = relationship(
        "Observation", back_populates="entity", cascade="all, delete-orphan"
    )
    claims: Mapped[list[Claim]] = relationship(
        "Claim", back_populates="subject_entity", cascade="all, delete-orphan"
    )
    outgoing_relationships: Mapped[list[Relationship]] = relationship(
        "Relationship",
        foreign_keys="Relationship.source_entity_id",
        back_populates="source_entity",
    )
    incoming_relationships: Mapped[list[Relationship]] = relationship(
        "Relationship",
        foreign_keys="Relationship.target_entity_id",
        back_populates="target_entity",
    )


class AmbiguousEntityMatch(Base):
    """Queue of ambiguous incoming entity references flagged for human review."""

    __tablename__ = "ambiguous_entity_matches"
    __table_args__ = (Index("ix_ambiguous_matches_status", "resolution_status"),)

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    source_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("sources.id", ondelete="CASCADE"), nullable=False
    )
    raw_entity_name: Mapped[str] = mapped_column(String(255), nullable=False)
    entity_type_hint: Mapped[str | None] = mapped_column(String(64), nullable=True)
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    candidate_entity_ids_json: Mapped[list[str]] = mapped_column(
        JSON, nullable=False, default=list
    )
    raw_payload_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    match_reason: Mapped[str] = mapped_column(Text, nullable=False)
    resolution_status: Mapped[str] = mapped_column(
        String(64), nullable=False, default=AmbiguousMatchStatus.PENDING_REVIEW.value
    )
    resolved_entity_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("entities.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now, onupdate=_utc_now
    )


class Observation(Base):
    """Normalised observation preserving original raw values and distinguishing observation vs ingestion time."""

    __tablename__ = "observations"
    __table_args__ = (
        CheckConstraint(
            "length(trim(observed_property)) > 0", name="ck_observations_property_nonempty"
        ),
        Index("ix_observations_entity_property", "entity_id", "observed_property"),
        Index("ix_observations_observed_at", "observed_at"),
        Index("ix_observations_source_id", "source_id"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    entity_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("entities.id", ondelete="CASCADE"), nullable=False
    )
    source_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("sources.id", ondelete="RESTRICT"), nullable=False
    )
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ingested_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now
    )
    observed_property: Mapped[str] = mapped_column(String(128), nullable=False)
    raw_property: Mapped[str] = mapped_column(String(128), nullable=False)
    observed_value: Mapped[str] = mapped_column(String(512), nullable=False)
    numeric_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    raw_value: Mapped[str | None] = mapped_column(String(512), nullable=True)
    measurement_unit: Mapped[str | None] = mapped_column(String(64), nullable=True)
    raw_unit: Mapped[str | None] = mapped_column(String(64), nullable=True)
    is_unknown: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    quality_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    import_fingerprint: Mapped[str | None] = mapped_column(String(64), nullable=True, unique=True)

    entity: Mapped[Entity] = relationship("Entity", back_populates="observations")
    source: Mapped[Source] = relationship("Source", back_populates="observations")
    claim_links: Mapped[list[ClaimEvidence]] = relationship(
        "ClaimEvidence", back_populates="observation", cascade="all, delete-orphan"
    )


class Claim(Base):
    """Proposition about an entity's property during a validity interval, evaluated by Layer D."""

    __tablename__ = "claims"
    __table_args__ = (
        CheckConstraint("version >= 1", name="ck_claims_version_positive"),
        CheckConstraint("length(trim(predicate)) > 0", name="ck_claims_predicate_nonempty"),
        CheckConstraint(
            "valid_to IS NULL OR valid_from IS NULL OR valid_to >= valid_from",
            name="ck_claims_valid_period",
        ),
        Index("ix_claims_subject_predicate", "subject_entity_id", "predicate"),
        Index("ix_claims_verification_status", "verification_status"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    subject_entity_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("entities.id", ondelete="CASCADE"), nullable=False
    )
    predicate: Mapped[str] = mapped_column(String(128), nullable=False)
    object_value: Mapped[str] = mapped_column(String(512), nullable=False)
    unit: Mapped[str | None] = mapped_column(String(64), nullable=True)
    is_unknown: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    valid_from: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    valid_to: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    verification_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default=VerificationStatus.UNREVIEWED.value
    )
    origin_type: Mapped[str] = mapped_column(
        String(32), nullable=False, default=ClaimOriginType.OBSERVATION_DERIVED.value
    )
    is_stale: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    supersedes_claim_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("claims.id", ondelete="SET NULL"), nullable=True
    )
    explanation: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now, onupdate=_utc_now
    )

    subject_entity: Mapped[Entity] = relationship("Entity", back_populates="claims")
    evidence_links: Mapped[list[ClaimEvidence]] = relationship(
        "ClaimEvidence", back_populates="claim", cascade="all, delete-orphan"
    )


class ClaimEvidence(Base):
    """Associates a Claim with supporting or contradicting Observation records."""

    __tablename__ = "claim_evidence"
    __table_args__ = (
        UniqueConstraint(
            "claim_id", "observation_id", "stance", name="uq_claim_observation_stance"
        ),
        CheckConstraint(
            f"stance IN ('{EvidenceStance.SUPPORTS.value}', '{EvidenceStance.CONTRADICTS.value}')",
            name="ck_claim_evidence_stance",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    claim_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("claims.id", ondelete="CASCADE"), nullable=False
    )
    observation_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("observations.id", ondelete="CASCADE"), nullable=False
    )
    stance: Mapped[str] = mapped_column(String(32), nullable=False)
    rationale: Mapped[str | None] = mapped_column(Text, nullable=True)

    claim: Mapped[Claim] = relationship("Claim", back_populates="evidence_links")
    observation: Mapped[Observation] = relationship("Observation", back_populates="claim_links")


class Relationship(Base):
    """Typed, optionally time-bounded relationship between two world-model entities."""

    __tablename__ = "relationships"
    __table_args__ = (
        CheckConstraint(
            "source_entity_id != target_entity_id", name="ck_relationships_distinct_entities"
        ),
        CheckConstraint(
            "valid_to IS NULL OR valid_from IS NULL OR valid_to >= valid_from",
            name="ck_relationships_valid_period",
        ),
        Index("ix_relationships_source_target", "source_entity_id", "target_entity_id"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    source_entity_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("entities.id", ondelete="CASCADE"), nullable=False
    )
    target_entity_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("entities.id", ondelete="CASCADE"), nullable=False
    )
    relationship_type: Mapped[str] = mapped_column(String(64), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    valid_from: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    valid_to: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now
    )

    source_entity: Mapped[Entity] = relationship(
        "Entity", foreign_keys=[source_entity_id], back_populates="outgoing_relationships"
    )
    target_entity: Mapped[Entity] = relationship(
        "Entity", foreign_keys=[target_entity_id], back_populates="incoming_relationships"
    )
    evidence_links: Mapped[list[RelationshipEvidence]] = relationship(
        "RelationshipEvidence", back_populates="relationship_record", cascade="all, delete-orphan"
    )


class RelationshipEvidence(Base):
    """Links a Relationship to supporting Source and optional Observation provenance."""

    __tablename__ = "relationship_evidence"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    relationship_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("relationships.id", ondelete="CASCADE"), nullable=False
    )
    source_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("sources.id", ondelete="RESTRICT"), nullable=False
    )
    observation_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("observations.id", ondelete="SET NULL"), nullable=True
    )

    relationship_record: Mapped[Relationship] = relationship(
        "Relationship", back_populates="evidence_links"
    )


class Event(Base):
    """Spatiotemporal incident or operational action linked to entities and evidence."""

    __tablename__ = "events"
    __table_args__ = (
        CheckConstraint("length(trim(title)) > 0", name="ck_events_title_nonempty"),
        CheckConstraint(
            "end_time IS NULL OR end_time >= start_time",
            name="ck_events_valid_window",
        ),
        Index("ix_events_start_time", "start_time"),
        Index("ix_events_event_type", "event_type"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    start_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    end_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    geometry_geojson: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    verification_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default=VerificationStatus.SUPPORTED.value
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now
    )

    entity_links: Mapped[list[EventEntity]] = relationship(
        "EventEntity", back_populates="event", cascade="all, delete-orphan"
    )
    evidence_links: Mapped[list[EventEvidence]] = relationship(
        "EventEvidence", back_populates="event", cascade="all, delete-orphan"
    )


class EventEntity(Base):
    """Associates an Event with participating/affected World Model Entities."""

    __tablename__ = "event_entities"
    __table_args__ = (UniqueConstraint("event_id", "entity_id", name="uq_event_entity"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    event_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("events.id", ondelete="CASCADE"), nullable=False
    )
    entity_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("entities.id", ondelete="CASCADE"), nullable=False
    )
    role: Mapped[str] = mapped_column(String(64), nullable=False, default="AFFECTED")

    event: Mapped[Event] = relationship("Event", back_populates="entity_links")


class EventEvidence(Base):
    """Links an Event to supporting Source and optional Observation records."""

    __tablename__ = "event_evidence"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    event_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("events.id", ondelete="CASCADE"), nullable=False
    )
    source_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("sources.id", ondelete="RESTRICT"), nullable=False
    )
    observation_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("observations.id", ondelete="SET NULL"), nullable=True
    )

    event: Mapped[Event] = relationship("Event", back_populates="evidence_links")


class ReviewAuditRecord(Base):
    """Immutable human review and verification state audit log (append-only)."""

    __tablename__ = "review_audit_records"
    __table_args__ = (
        CheckConstraint("length(trim(actor)) > 0", name="ck_reviews_actor_nonempty"),
        CheckConstraint("length(trim(reason)) > 0", name="ck_reviews_reason_nonempty"),
        Index("ix_reviews_target", "target_record_type", "target_record_id"),
        Index("ix_reviews_timestamp", "timestamp"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    target_record_type: Mapped[str] = mapped_column(String(32), nullable=False)
    target_record_id: Mapped[str] = mapped_column(String(64), nullable=False)
    action: Mapped[str] = mapped_column(String(64), nullable=False)
    actor: Mapped[str] = mapped_column(String(128), nullable=False)
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now
    )
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    previous_state_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    new_state_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
