# Database Schema — Core Information Model

Implemented in `backend/app/models/entities.py` using SQLAlchemy 2.0 (`DeclarativeBase`, `Mapped`, `mapped_column`) with SQLite `PRAGMA foreign_keys=ON` and PostgreSQL/PostGIS migration compatibility.

## Tables & Constraints

### 1. `sources`
- `id` (`VARCHAR(64)`, PK)
- `name` (`VARCHAR(255)`, NOT NULL, non-empty check)
- `source_type` (`VARCHAR(64)`, NOT NULL, indexed)
- `original_reference` (`VARCHAR(512)`, NOT NULL)
- `licence` (`VARCHAR(255)`, NULL)
- `ingested_at` (`DATETIME(timezone=True)`, NOT NULL)
- `original_content_ref` (`TEXT`, NULL)
- `content_hash` (`VARCHAR(64)`, UNIQUE, NULL) — SHA-256 digest preventing duplicate file imports
- `parent_source_id` (`VARCHAR(64)`, FK → `sources.id`, check `parent_source_id != id`, indexed)
- `derivation_notes`, `reliability_notes` (`TEXT`, NULL)

### 2. `entities`
- `id` (`VARCHAR(64)`, PK)
- `canonical_key` (`VARCHAR(160)`, UNIQUE, NOT NULL)
- `entity_type` (`VARCHAR(64)`, NOT NULL, indexed)
- `name` (`VARCHAR(255)`, NOT NULL, non-empty check)
- `description` (`TEXT`, NOT NULL)
- `aliases_json`, `properties_json`, `geometry_geojson` (`JSON`)
- `centroid_lat`, `centroid_lon`, `bbox_min_lat`, `bbox_min_lon`, `bbox_max_lat`, `bbox_max_lon` (`FLOAT`, WGS84 range check constraints `[-90, 90]` and `[-180, 180]`)
- `created_at`, `updated_at` (`DATETIME(timezone=True)`, NOT NULL)

### 3. `ambiguous_entity_matches`
- `id` (`VARCHAR(64)`, PK)
- `source_id` (FK → `sources.id`)
- `raw_entity_name`, `entity_type_hint`, `latitude`, `longitude`
- `candidate_entity_ids_json`, `raw_payload_json` (`JSON`)
- `match_reason` (`TEXT`), `resolution_status` (`VARCHAR(64)`, indexed), `resolved_entity_id` (FK → `entities.id`)

### 4. `observations`
- `id` (`VARCHAR(64)`, PK)
- `entity_id` (FK → `entities.id`, indexed with `observed_property`)
- `source_id` (FK → `sources.id`, RESTRICT on delete)
- `observed_at`, `ingested_at` (`DATETIME(timezone=True)`, NOT NULL)
- `observed_property`, `raw_property` (`VARCHAR(128)`, NOT NULL)
- `observed_value` (`VARCHAR(512)`), `numeric_value` (`FLOAT`), `raw_value` (`VARCHAR(512)`)
- `measurement_unit`, `raw_unit` (`VARCHAR(64)`)
- `is_unknown` (`BOOLEAN`, NOT NULL)
- `quality_notes` (`TEXT`), `import_fingerprint` (`VARCHAR(64)`, UNIQUE)

### 5. `claims` & `claim_evidence`
- `claims`: `id` (PK), `subject_entity_id` (FK → `entities.id`), `predicate`, `object_value`, `unit`, `is_unknown`, `valid_from`, `valid_to` (check `valid_to >= valid_from`), `verification_status` (indexed), `origin_type`, `is_stale`, `version` (check `>= 1`), `supersedes_claim_id` (self-FK), `explanation`, `created_at`, `updated_at`.
- `claim_evidence`: `id` (PK), `claim_id` (FK → `claims.id`), `observation_id` (FK → `observations.id`), `stance` (`SUPPORTS` | `CONTRADICTS`), `rationale`, `UNIQUE(claim_id, observation_id, stance)`.

### 6. `relationships` & `relationship_evidence`
- `relationships`: `id` (PK), `source_entity_id` (FK), `target_entity_id` (FK, check `source != target`), `relationship_type`, `description`, `valid_from`, `valid_to`, `created_at`.
- `relationship_evidence`: `id` (PK), `relationship_id` (FK), `source_id` (FK), `observation_id` (FK, nullable).

### 7. `events`, `event_entities`, & `event_evidence`
- `events`: `id` (PK), `event_type`, `title`, `description`, `start_time`, `end_time` (check `end_time >= start_time`), `geometry_geojson`, `latitude`, `longitude`, `verification_status`, `created_at`.
- Join tables `event_entities` (`UNIQUE(event_id, entity_id)`) and `event_evidence`.

### 8. `review_audit_records`
- `id` (PK), `target_record_type`, `target_record_id`, `action`, `actor` (non-empty check), `timestamp`, `reason` (non-empty check), `previous_state_json` (`JSON`), `new_state_json` (`JSON`).
