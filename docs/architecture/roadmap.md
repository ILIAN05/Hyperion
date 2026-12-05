# Technical Development Roadmap

## Prototype 001 (`v0.0.1` — Completed Foundation)
- Six-layer local-first IFE architecture (`Acquisition`, `Normalisation`, `World Model`, `Verification`, `Analysis`, `Workstation UI`).
- Deterministic source-independence DAG, temporal overlap vs progression reasoning, freshness checks, and immutable human review audit trail.
- Ion-free CesiumJS 3D globe, Cytoscape.js provenance graph, dual-clock timeline, and synthetic *Valderen-aan-de-Demer* flood scenario.

## Prototype 002 (`v0.0.2` — Sovereign Geospatial & PostGIS Scale)
- Activate PostgreSQL 16 + PostGIS native `GEOMETRY(Geometry, 4326)` storage and `GIST` spatial indexing behind `SpatialIndexAdapter`.
- Implement concrete `STACCatalogProvider` for the **Copernicus Data Space Ecosystem** (Sentinel-1 SAR water-mask & Sentinel-2 optical scene discovery).
- Add windowed **Cloud Optimized GeoTIFF (COG)** tile serving onto the CesiumJS globe for comparing satellite flood extents against municipal reports.

## Prototype 003 (`v0.0.3` — Bitemporal Knowledge Graph & Sovereign Local AI)
- Full bitemporal query slider (`as_of_valid_time` × `as_of_transaction_time`) replaying how situational understanding evolved minute-by-minute.
- Optional sovereign local model adapter implementing `EvidenceLinkedSynthesisProvider` (`backend/app/analysis/interfaces.py`) with mandatory claim/observation citation verification.
- Authenticated multi-analyst review workflows with cryptographic audit-log signing.
