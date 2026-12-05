export type VerificationStatus =
  | "UNREVIEWED"
  | "SUPPORTED"
  | "CONTRADICTED"
  | "UNCERTAIN"
  | "WITHDRAWN";

export type EntityType =
  | "BRIDGE"
  | "ROAD"
  | "RIVER"
  | "WATER_SENSOR"
  | "WEATHER_STATION"
  | "FLOOD_ZONE"
  | "FACILITY";

export type SourceType =
  | "SENSOR_TELEMETRY"
  | "MUNICIPAL_REPORT"
  | "FIELD_INSPECTION"
  | "PUBLIC_REPORT"
  | "NEWS_BULLETIN"
  | "REGIONAL_AGGREGATOR"
  | "SYNTHETIC_DATASET"
  | "MANUAL_ENTRY";

export type WorkspaceSection =
  | "overview"
  | "globe"
  | "world_model"
  | "graph"
  | "sources"
  | "events"
  | "verification"
  | "timeline"
  | "settings";

export interface GeoJSONGeometry {
  type: "Point" | "LineString" | "Polygon" | "MultiPoint" | "MultiLineString" | "MultiPolygon";
  coordinates: unknown;
}

export interface HealthInfo {
  status: string;
  app_name: string;
  subtitle: string;
  version: string;
  environment: string;
  synthetic_mode: boolean;
  database_dialect: string;
  reference_time_utc: string;
  freshness_threshold_hours: number;
}

export interface SourceRecord {
  id: string;
  name: string;
  source_type: SourceType | string;
  original_reference: string;
  licence: string | null;
  ingested_at: string;
  original_content_ref: string | null;
  content_hash: string | null;
  parent_source_id: string | null;
  root_source_id: string | null;
  derivation_depth: number;
  derivation_chain: string[];
  derivation_notes: string | null;
  reliability_notes: string | null;
  observation_count: number;
}

export interface ObservationRecord {
  id: string;
  entity_id: string;
  entity_name: string | null;
  source_id: string;
  source_name: string | null;
  root_source_id: string | null;
  observed_at: string;
  ingested_at: string;
  observed_property: string;
  raw_property: string;
  observed_value: string;
  numeric_value: number | null;
  raw_value: string | null;
  measurement_unit: string | null;
  raw_unit: string | null;
  is_unknown: boolean;
  quality_notes: string | null;
}

export interface ClaimEvidenceItem {
  observation_id: string;
  stance: "SUPPORTS" | "CONTRADICTS" | string;
  rationale: string | null;
  observed_at: string;
  ingested_at: string;
  observed_property: string;
  observed_value: string;
  measurement_unit: string | null;
  source_id: string;
  source_name: string;
  source_type: string;
  parent_source_id: string | null;
  root_source_id: string;
  is_derived_source: boolean;
}

export interface ReviewAuditRecord {
  id: string;
  target_record_type: string;
  target_record_id: string;
  action: string;
  actor: string;
  timestamp: string;
  reason: string;
  previous_state_json: Record<string, unknown>;
  new_state_json: Record<string, unknown>;
}

export interface ClaimRecord {
  id: string;
  subject_entity_id: string;
  subject_entity_name: string | null;
  predicate: string;
  object_value: string;
  unit: string | null;
  is_unknown: boolean;
  valid_from: string | null;
  valid_to: string | null;
  verification_status: VerificationStatus;
  origin_type: string;
  is_stale: boolean;
  version: number;
  supersedes_claim_id: string | null;
  explanation: string;
  independent_support_count: number;
  independent_contradict_count: number;
  supporting_evidence: ClaimEvidenceItem[];
  contradicting_evidence: ClaimEvidenceItem[];
  review_history: ReviewAuditRecord[];
  created_at: string;
  updated_at: string;
}

export interface RelationshipRecord {
  id: string;
  source_entity_id: string;
  source_entity_name: string | null;
  target_entity_id: string;
  target_entity_name: string | null;
  relationship_type: string;
  description: string | null;
  valid_from: string | null;
  valid_to: string | null;
  evidence_source_ids: string[];
  evidence_observation_ids: string[];
}

export interface EventRecord {
  id: string;
  event_type: string;
  title: string;
  description: string;
  start_time: string;
  end_time: string | null;
  geometry_geojson: GeoJSONGeometry | null;
  latitude: number | null;
  longitude: number | null;
  verification_status: VerificationStatus;
  entity_ids: string[];
  entity_names: string[];
  source_ids: string[];
  observation_ids: string[];
  created_at: string;
}

export interface EntitySummary {
  id: string;
  canonical_key: string;
  entity_type: EntityType;
  name: string;
  description: string;
  aliases: string[];
  properties: Record<string, unknown>;
  geometry_geojson: GeoJSONGeometry | null;
  centroid_lat: number | null;
  centroid_lon: number | null;
  primary_verification_status: VerificationStatus;
  has_contradiction: boolean;
  claim_count: number;
  observation_count: number;
  created_at: string;
  updated_at: string;
}

export interface EntityDetail extends EntitySummary {
  deterministic_summary: string;
  claims: ClaimRecord[];
  observations: ObservationRecord[];
  relationships: RelationshipRecord[];
  events: EventRecord[];
}

export interface AmbiguousMatchRecord {
  id: string;
  source_id: string;
  raw_entity_name: string;
  entity_type_hint: string | null;
  latitude: number | null;
  longitude: number | null;
  candidate_entity_ids: string[];
  candidate_entity_names: string[];
  raw_payload_json: Record<string, unknown>;
  match_reason: string;
  resolution_status: string;
  resolved_entity_id: string | null;
  created_at: string;
  updated_at: string;
}

export interface GraphNode {
  id: string;
  node_kind: "ENTITY" | "SOURCE" | "CLAIM";
  label: string;
  sub_type: string;
  verification_status: VerificationStatus | null;
  entity_id: string | null;
  metadata: Record<string, unknown>;
}

export interface GraphEdge {
  id: string;
  source: string;
  target: string;
  edge_kind:
    | "RELATIONSHIP"
    | "EVIDENCE_SUPPORTS"
    | "EVIDENCE_CONTRADICTS"
    | "DERIVED_FROM"
    | "SUBJECT_OF";
  label: string;
  metadata: Record<string, unknown>;
}

export interface GraphPayload {
  nodes: GraphNode[];
  edges: GraphEdge[];
}

export interface TimelineEntry {
  id: string;
  entry_kind: "OBSERVATION" | "EVENT" | "CLAIM_UPDATE" | "VERIFICATION_CHANGE" | "HUMAN_REVIEW";
  primary_time: string;
  observed_at: string | null;
  ingested_at: string | null;
  title: string;
  summary: string;
  verification_status: VerificationStatus | null;
  entity_id: string | null;
  entity_name: string | null;
  source_id: string | null;
  source_name: string | null;
  claim_id: string | null;
  record_id: string;
}

export interface VerificationSummary {
  status_counts: Record<string, number>;
  unresolved_contradictions: ClaimRecord[];
  uncertain_or_stale_claims: ClaimRecord[];
  unreviewed_claims: ClaimRecord[];
  derived_source_links_count: number;
  ambiguous_entity_matches: AmbiguousMatchRecord[];
  recent_reviews: ReviewAuditRecord[];
}

export interface DashboardSummary {
  scenario_name: string;
  synthetic_notice: string;
  reference_time_utc: string;
  totals: Record<string, number>;
  entities_by_type: Record<string, number>;
  sources_by_type: Record<string, number>;
  claims_by_status: Record<string, number>;
  contradicted_claims_count: number;
  stale_claims_count: number;
  pending_ambiguous_matches_count: number;
  derived_sources_count: number;
  situation_brief: string;
  priority_contradictions: ClaimRecord[];
  recent_events: EventRecord[];
  recent_changes: TimelineEntry[];
}

export interface SearchResults {
  query: string;
  entities: EntitySummary[];
  claims: ClaimRecord[];
  sources: SourceRecord[];
  events: EventRecord[];
}

export interface ImportResult {
  status: string;
  source_id: string | null;
  content_hash: string;
  duplicate_detected: boolean;
  entities_created_or_matched: number;
  observations_created: number;
  claims_created_or_evaluated: number;
  ambiguous_matches_flagged: number;
  errors: Array<{ row_or_item: string; field: string | null; message: string }>;
  message: string;
}
