# REST API Reference — Prototype 001

Interactive OpenAPI 3.1 documentation is automatically served at `http://127.0.0.1:8000/api/docs` and `/api/openapi.json`.

## Endpoint Summary

| Method | Path | Purpose |
| :--- | :--- | :--- |
| `GET` | `/api/health` | Service status, DB dialect, synthetic mode flag, and reference clock. |
| `GET` | `/api/dashboard` | Live DB-derived world model, verification, and event metrics + situation brief. |
| `GET` | `/api/entities` | List entities filtered by `entity_type`, `verification_status`, `source_id`, `search`, `observed_after`, `observed_before`. |
| `GET` | `/api/entities/{entity_id}` | Full entity detail: deterministic summary, claims, raw/normalised observations, relationships, events. |
| `GET` | `/api/sources` | List sources with SHA-256 content hashes, observation counts, and derivation chains (`derived_only=true`). |
| `GET` | `/api/sources/{source_id}` | Retrieve single source record and derivation lineage. |
| `GET` | `/api/observations` | List normalised observations alongside preserved raw values (`entity_id`, `source_id`, `observed_property`). |
| `POST` | `/api/observations` | Register manual observation (`ManualObservationCreate`) and run deterministic claim verification. |
| `GET` | `/api/claims` | List claims filtered by `verification_status`, `entity_id`, or `stale_only=true`. |
| `GET` | `/api/claims/{claim_id}` | Retrieve single claim with supporting/contradicting evidence and review audit history. |
| `GET` | `/api/relationships` | List structural relationships (`entity_id` filter). |
| `GET` | `/api/events` | List spatiotemporal flood/infrastructure events with linked entities and sources. |
| `GET` | `/api/graph` | Build Cytoscape-compatible graph (`focus_entity_id`, `include_sources`, `include_claims`, `verification_status`). |
| `GET` | `/api/verification` | Retrieve unresolved contradictions, uncertain/stale claims, ambiguous entity matches, and recent reviews. |
| `POST` | `/api/verification/recompute` | Re-evaluate non-human-locked claims against deterministic verification rules. |
| `POST` | `/api/verification/ambiguous-matches/{match_id}/resolve` | Link or dismiss an ambiguous entity candidate with audit trail. |
| `GET` | `/api/reviews` | List immutable `ReviewAuditRecord` entries (`target_record_id` filter). |
| `POST` | `/api/reviews` | Submit human claim review (`claim_id`, `new_status`, `actor`, `reason`), incrementing claim version. |
| `GET` | `/api/timeline` | Chronological stream ordered by `sort_by=observed` or `sort_by=ingested`. |
| `GET` | `/api/search` | Global search (`?q=...`) across entities, claims, sources, and events. |
| `POST` | `/api/import/file` | Multipart upload for `.csv`, `.json`, or `.geojson` datasets (enforces 5 MiB limit & SHA-256 duplicate guard). |
| `POST` | `/api/import/raw` | JSON body import of raw CSV/JSON/GeoJSON text. |
| `POST` | `/api/system/reset` | Deterministically drop and re-seed the synthetic demonstration database. |
