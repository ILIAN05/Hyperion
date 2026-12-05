# System Architecture Overview — Prototype 001

## Conceptual Layers

1. **Layer A — Acquisition (`backend/app/acquisition/importer.py`)**
   - Accepts CSV, JSON, GeoJSON, and manual workstation entries.
   - Enforces UTF-8 decoding, `IFE_MAX_IMPORT_BYTES` (5 MiB default), SHA-256 file-level duplicate detection, and observation-level fingerprint deduplication.
   - Produces structured row/feature validation errors without halting valid sibling rows in partial imports or executing embedded code.

2. **Layer B — Normalisation (`backend/app/normalisation/normaliser.py`)**
   - Normalises all timestamps to timezone-aware ISO-8601 UTC.
   - Normalises units (`cm → m`, `mm → m` for depth/stage, `km/h → m/s`, `°F → degC`, `tonnes → t`) and property names (`bridge_status → operational_status`, `water_level_cm → water_level_m`).
   - Preserves `raw_property`, `raw_value`, and `raw_unit` alongside normalised values and sets `is_unknown = True` for missing/sentinel inputs.

3. **Layer C — Dynamic World Model (`backend/app/models/entities.py`, `backend/app/world_model/`)**
   - Stores `Entity`, `Source`, `Observation`, `Claim`, `ClaimEvidence`, `Relationship`, `Event`, and `AmbiguousEntityMatch`.
   - Deterministic entity resolution (`matching.py`) matches exact IDs, canonical slugs, and unique registered aliases; multi-candidate lexical/spatial matches (`≤ 450 m`) are routed to `ambiguous_entity_matches`.

4. **Layer D — Evidence & Verification Engine (`backend/app/verification/`)**
   - Pure functional rule evaluator (`rules.py`) + transactional service (`service.py`).
   - Evaluates transitive root-source independence, overlapping vs sequential validity windows, quantitative measurement tolerances, and freshness thresholds.
   - Persists human reviews via append-only `ReviewAuditRecord` entries.

5. **Layer E — Analysis (`backend/app/analysis/engine.py`)**
   - Multi-criteria entity/claim filtering, global search, Cytoscape graph projection, dual-clock timeline assembly, and deterministic template-based briefings.

6. **Layer F — Integrated Workstation (`frontend/src/`)**
   - React 18 + TypeScript + Vite single-page workstation synchronising CesiumJS 3D Globe, Cytoscape.js Knowledge Graph, Timeline, World Model, Sources, Events, and Verification views around shared entity selection context.
