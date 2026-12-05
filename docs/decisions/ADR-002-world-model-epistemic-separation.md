# ADR-002: Epistemic Separation in the Dynamic World Model

- **Status**: Accepted
- **Date**: 2026-12-04
- **Context**: Conventional dashboards overwrite object attributes (`bridge.status = "OPEN"`) whenever a new message arrives, destroying provenance, hiding contradictions, and conflating what *exists* with what is *reported*.

## Decision

We separate the World Model into distinct epistemic tiers:

1. **`Entity`**: Represents a real-world object or spatial feature (e.g., *Sint-Maartensbrug*, *Gauge WL-02*, *Flood Zone A*) with stable identity, canonical type, geometry, and lifecycle metadata—**never** unverified mutable claims masquerading as intrinsic truth.
2. **`Source`**: Represents an information origin (sensor telemetry stream, municipal inspection report, public report, secondary news bulletin) including ingestion timestamp, SHA-256 byte integrity hash, licence, and optional `parent_source_id` derivation reference.
3. **`Observation`**: An immutable record of what a specific `Source` observed about an `Entity` property at `observed_at` (distinct from `ingested_at`), preserving both `raw_value`/`raw_unit` and `normalised_value`/`normalised_unit` plus explicit `is_unknown` markers.
4. **`Claim`**: A versioned proposition `(subject_entity_id, predicate, object_value)` scoped to `[valid_from, valid_to]`, linked via `ClaimEvidence` (`SUPPORTS` or `CONTRADICTS`) to underlying `Observation` records and carrying an explicit `VerificationStatus` and deterministic `explanation`.
5. **`AmbiguousEntityMatch`**: When incoming records lack a deterministic identifier and match multiple spatial/lexical candidates, they are queued in `ambiguous_entity_matches` rather than auto-merged.

## Consequences
- Multiple contradictory reports about the same bridge or sensor coexist safely without data loss.
- Every analytical view can trace any claim back to specific observations and root sources.
- Temporal analysis can distinguish when an event occurred (`observed_at` / `valid_from`) from when the platform learned of it (`ingested_at`).
