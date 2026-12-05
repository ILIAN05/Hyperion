# Changelog

All notable changes to the **SOVEREIGN INTELLIGENCE — Intelligence Fusion Engine (IFE)** project are documented in this file.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to Semantic Versioning starting at experimental prototype `0.0.1`.

## [0.0.1] — 2026-12-04 (Prototype 001)

### Added
- **Repository Foundation & Governance**:
  - Established six-layer IFE repository structure (`backend/`, `frontend/`, `data/synthetic/`, `tests/`, `docs/`, `scripts/`, `experiments/`).
  - Added `AGENTS.md` for multi-agent architectural consistency and 5 initial Architecture Decision Records (`ADR-001` through `ADR-005`).
- **Core Information Model & Persistence (SQLAlchemy 2.0 + SQLite)**:
  - Implemented relational models with explicit foreign-key, check, and uniqueness constraints for `Source`, `Entity`, `AmbiguousEntityMatch`, `Observation`, `Claim`, `ClaimEvidence`, `Relationship`, `RelationshipEvidence`, `Event`, `EventEntity`, `EventEvidence`, and `ReviewAuditRecord`.
  - Preserved PostgreSQL/PostGIS migration boundary via structured GeoJSON/bbox columns and dialect-agnostic SQLAlchemy 2.0 queries.
- **Layer A (Acquisition) & Layer B (Normalisation)**:
  - Implemented CSV, JSON, GeoJSON, and manual observation importers with SHA-256 duplicate-import guards, payload size limits, and row-level validation reporting.
  - Implemented timestamp UTC standardisation, physical unit normalisation (`cm -> m`, `km/h -> m/s`, `mm`, `degC`), WGS84 coordinate validation, explicit `UNKNOWN` representation, and raw-value preservation.
- **Layer C (Dynamic World Model) & Deterministic Entity Matching**:
  - Separated real-world entities from observations and claims.
  - Added deterministic entity matching by canonical ID/external reference/alias with explicit flagging of ambiguous spatial/name candidates for human review.
- **Layer D (Evidence & Verification Engine)**:
  - Implemented deterministic rule-based verification (`UNREVIEWED`, `SUPPORTED`, `CONTRADICTED`, `UNCERTAIN`, `WITHDRAWN`) without synthetic probability scores.
  - Added transitive `parent_source_id` lineage checks so derived/reposted reports do not count as independent corroboration.
  - Distinguished valid historical state transitions from overlapping-period contradictions and configurable observation staleness.
  - Added human review workflow with immutable `ReviewAuditRecord` audit trail.
- **Layer E (Analysis) & REST API**:
  - Implemented FastAPI endpoints across `/api/health`, `/api/entities`, `/api/sources`, `/api/observations`, `/api/claims`, `/api/relationships`, `/api/events`, `/api/verification`, `/api/reviews`, `/api/timeline`, `/api/search`, `/api/import`, and `/api/dashboard`, plus `/api/system/reset`.
  - Added deterministic template-based, evidence-linked entity and situation summaries.
- **Synthetic Civilian Flood-Management Scenario**:
  - Created deterministic *Valderen-aan-de-Demer* synthetic flood dataset (25 entities, 150+ records) covering bridges, roads, river reach, water-level sensors, weather stations, flood-area polygons, municipal/public reports, multi-hop derived sources, contradictions, historical transitions, stale sensors, missing values, invalid sample records, and ambiguous entity matches.
- **Layer F (Integrated Intelligence Workstation UI)**:
  - Implemented React + TypeScript + Vite frontend featuring dark navy/charcoal analytical styling, Ion-free CesiumJS 3D globe (with offline grid and 2D vector fallback), Cytoscape.js knowledge graph, dual-timestamp timeline (`observed_at` vs `ingested_at`), dedicated Evidence & Verification review workspace, and synchronized cross-view entity inspection.
- **Future Integration Interfaces**:
  - Defined clean protocol boundaries for Copernicus Data Space / STAC / COG geospatial ingestion and optional local evidence-linked AI synthesis.
