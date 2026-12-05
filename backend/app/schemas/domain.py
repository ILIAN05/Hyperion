"""Strict Pydantic v2 schemas for API requests, responses, and analytical payloads."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from backend.app.core.enums import (
    AmbiguousMatchStatus,
    ClaimOriginType,
    EntityType,
    EventType,
    EvidenceStance,
    RelationshipType,
    ReviewAction,
    ReviewTargetType,
    SourceType,
    TimelineEntryKind,
    VerificationStatus,
)


class HealthOut(BaseModel):
    status: str
    app_name: str
    subtitle: str
    version: str
    environment: str
    synthetic_mode: bool
    database_dialect: str
    reference_time_utc: datetime
    freshness_threshold_hours: float


class SourceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    source_type: SourceType | str
    original_reference: str
    licence: str | None = None
    ingested_at: datetime
    original_content_ref: str | None = None
    content_hash: str | None = None
    parent_source_id: str | None = None
    root_source_id: str | None = None
    derivation_depth: int = 0
    derivation_chain: list[str] = Field(default_factory=list)
    derivation_notes: str | None = None
    reliability_notes: str | None = None
    observation_count: int = 0


class ObservationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    entity_id: str
    entity_name: str | None = None
    source_id: str
    source_name: str | None = None
    root_source_id: str | None = None
    observed_at: datetime
    ingested_at: datetime
    observed_property: str
    raw_property: str
    observed_value: str
    numeric_value: float | None = None
    raw_value: str | None = None
    measurement_unit: str | None = None
    raw_unit: str | None = None
    is_unknown: bool
    quality_notes: str | None = None


class ClaimEvidenceOut(BaseModel):
    observation_id: str
    stance: EvidenceStance | str
    rationale: str | None = None
    observed_at: datetime
    ingested_at: datetime
    observed_property: str
    observed_value: str
    measurement_unit: str | None = None
    source_id: str
    source_name: str
    source_type: str
    parent_source_id: str | None = None
    root_source_id: str
    is_derived_source: bool


class ClaimOut(BaseModel):
    id: str
    subject_entity_id: str
    subject_entity_name: str | None = None
    predicate: str
    object_value: str
    unit: str | None = None
    is_unknown: bool
    valid_from: datetime | None = None
    valid_to: datetime | None = None
    verification_status: VerificationStatus | str
    origin_type: ClaimOriginType | str
    is_stale: bool
    version: int
    supersedes_claim_id: str | None = None
    explanation: str
    independent_support_count: int = 0
    independent_contradict_count: int = 0
    supporting_evidence: list[ClaimEvidenceOut] = Field(default_factory=list)
    contradicting_evidence: list[ClaimEvidenceOut] = Field(default_factory=list)
    review_history: list[ReviewAuditOut] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class RelationshipOut(BaseModel):
    id: str
    source_entity_id: str
    source_entity_name: str | None = None
    target_entity_id: str
    target_entity_name: str | None = None
    relationship_type: RelationshipType | str
    description: str | None = None
    valid_from: datetime | None = None
    valid_to: datetime | None = None
    evidence_source_ids: list[str] = Field(default_factory=list)
    evidence_observation_ids: list[str] = Field(default_factory=list)


class EventOut(BaseModel):
    id: str
    event_type: EventType | str
    title: str
    description: str
    start_time: datetime
    end_time: datetime | None = None
    geometry_geojson: dict[str, Any] | None = None
    latitude: float | None = None
    longitude: float | None = None
    verification_status: VerificationStatus | str
    entity_ids: list[str] = Field(default_factory=list)
    entity_names: list[str] = Field(default_factory=list)
    source_ids: list[str] = Field(default_factory=list)
    observation_ids: list[str] = Field(default_factory=list)
    created_at: datetime


class ReviewAuditOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    target_record_type: ReviewTargetType | str
    target_record_id: str
    action: ReviewAction | str
    actor: str
    timestamp: datetime
    reason: str
    previous_state_json: dict[str, Any]
    new_state_json: dict[str, Any]


ClaimOut.model_rebuild()


class EntitySummaryOut(BaseModel):
    id: str
    canonical_key: str
    entity_type: EntityType | str
    name: str
    description: str
    aliases: list[str] = Field(default_factory=list)
    properties: dict[str, Any] = Field(default_factory=dict)
    geometry_geojson: dict[str, Any] | None = None
    centroid_lat: float | None = None
    centroid_lon: float | None = None
    primary_verification_status: VerificationStatus | str = VerificationStatus.UNREVIEWED.value
    has_contradiction: bool = False
    claim_count: int = 0
    observation_count: int = 0
    created_at: datetime
    updated_at: datetime


class EntityDetailOut(EntitySummaryOut):
    deterministic_summary: str
    claims: list[ClaimOut] = Field(default_factory=list)
    observations: list[ObservationOut] = Field(default_factory=list)
    relationships: list[RelationshipOut] = Field(default_factory=list)
    events: list[EventOut] = Field(default_factory=list)


class AmbiguousMatchOut(BaseModel):
    id: str
    source_id: str
    raw_entity_name: str
    entity_type_hint: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    candidate_entity_ids: list[str] = Field(default_factory=list)
    candidate_entity_names: list[str] = Field(default_factory=list)
    raw_payload_json: dict[str, Any] = Field(default_factory=dict)
    match_reason: str
    resolution_status: AmbiguousMatchStatus | str
    resolved_entity_id: str | None = None
    created_at: datetime
    updated_at: datetime


class ManualObservationCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    entity_id: str = Field(..., min_length=2, max_length=64)
    source_name: str = Field(..., min_length=2, max_length=255)
    source_type: SourceType = SourceType.MANUAL_ENTRY
    source_reference: str = Field(default="manual://analyst-workstation", max_length=512)
    parent_source_id: str | None = Field(default=None, max_length=64)
    observed_at: datetime
    observed_property: str = Field(..., min_length=1, max_length=128)
    observed_value: str | None = Field(default=None, max_length=512)
    measurement_unit: str | None = Field(default=None, max_length=64)
    quality_notes: str | None = Field(default=None, max_length=1000)
    create_claim: bool = True
    valid_from: datetime | None = None
    valid_to: datetime | None = None

    @field_validator("entity_id", "source_name", "observed_property")
    @classmethod
    def _strip_nonempty(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field cannot be blank or whitespace only.")
        return cleaned


class ReviewCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    claim_id: str = Field(..., min_length=2, max_length=64)
    new_status: VerificationStatus
    actor: str = Field(..., min_length=2, max_length=128)
    reason: str = Field(..., min_length=5, max_length=2000)

    @field_validator("actor", "reason")
    @classmethod
    def _validate_nonblank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Actor and reason must not be blank.")
        return cleaned


class AmbiguousMatchResolveRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    action: ReviewAction
    resolved_entity_id: str | None = Field(default=None, max_length=64)
    actor: str = Field(..., min_length=2, max_length=128)
    reason: str = Field(..., min_length=5, max_length=2000)


class ImportErrorDetail(BaseModel):
    row_or_item: str
    field: str | None = None
    message: str


class ImportResultOut(BaseModel):
    status: str  # "IMPORTED", "DUPLICATE_SKIPPED", "PARTIAL_WITH_ERRORS", "REJECTED"
    source_id: str | None = None
    content_hash: str
    duplicate_detected: bool = False
    entities_created_or_matched: int = 0
    observations_created: int = 0
    claims_created_or_evaluated: int = 0
    ambiguous_matches_flagged: int = 0
    errors: list[ImportErrorDetail] = Field(default_factory=list)
    message: str


class GraphNodeOut(BaseModel):
    id: str
    node_kind: str  # "ENTITY", "SOURCE", "CLAIM"
    label: str
    sub_type: str
    verification_status: str | None = None
    entity_id: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class GraphEdgeOut(BaseModel):
    id: str
    source: str
    target: str
    edge_kind: str  # "RELATIONSHIP", "EVIDENCE_SUPPORTS", "EVIDENCE_CONTRADICTS", "DERIVED_FROM", "SUBJECT_OF"
    label: str
    metadata: dict[str, Any] = Field(default_factory=dict)


class GraphPayloadOut(BaseModel):
    nodes: list[GraphNodeOut]
    edges: list[GraphEdgeOut]


class TimelineEntryOut(BaseModel):
    id: str
    entry_kind: TimelineEntryKind | str
    primary_time: datetime
    observed_at: datetime | None = None
    ingested_at: datetime | None = None
    title: str
    summary: str
    verification_status: str | None = None
    entity_id: str | None = None
    entity_name: str | None = None
    source_id: str | None = None
    source_name: str | None = None
    claim_id: str | None = None
    record_id: str


class VerificationSummaryOut(BaseModel):
    status_counts: dict[str, int]
    unresolved_contradictions: list[ClaimOut]
    uncertain_or_stale_claims: list[ClaimOut]
    unreviewed_claims: list[ClaimOut]
    derived_source_links_count: int
    ambiguous_entity_matches: list[AmbiguousMatchOut]
    recent_reviews: list[ReviewAuditOut]


class SearchResultsOut(BaseModel):
    query: str
    entities: list[EntitySummaryOut]
    claims: list[ClaimOut]
    sources: list[SourceOut]
    events: list[EventOut]


class DashboardSummaryOut(BaseModel):
    scenario_name: str
    synthetic_notice: str
    reference_time_utc: datetime
    totals: dict[str, int]
    entities_by_type: dict[str, int]
    sources_by_type: dict[str, int]
    claims_by_status: dict[str, int]
    contradicted_claims_count: int
    stale_claims_count: int
    pending_ambiguous_matches_count: int
    derived_sources_count: int
    situation_brief: str
    priority_contradictions: list[ClaimOut]
    recent_events: list[EventOut]
    recent_changes: list[TimelineEntryOut]
