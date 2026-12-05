# Deterministic Verification Rules (Layer D)

Implemented in `backend/app/verification/rules.py` and orchestrated in `backend/app/verification/service.py`.

## Evaluation Pipeline

1. **Preservation of Withdrawn & Human-Reviewed Claims**
   - Claims adjudicated by a human reviewer (`ReviewAuditRecord`) retain their assigned status unless explicitly re-reviewed.
   - `WITHDRAWN` claims remain stored for historical provenance and are excluded from triggering false contradictions against active claims.

2. **Explicit Unknowns (`is_unknown = True`)**
   - Observations/claims with missing or sentinel values (`"UNKNOWN"`, `"N/A"`, `null`) receive `UNCERTAIN` with an explicit missing-information explanation.

3. **Unsupported / Hypothetical Assertions (Test 003)**
   - Claims with zero supporting `Observation` links are never marked `SUPPORTED`; `MANUAL_HYPOTHESIS` claims are marked `UNCERTAIN` and imported unbacked assertions `UNREVIEWED`, with an explicit unsupported provenance warning.

4. **Transitive Source Independence (`resolve_source_lineage`, Test 004)**
   - Each observation's `source_id` is traversed up `parent_source_id` pointers to its `root_source_id` (detecting cycles safely).
   - `independent_support_roots` counts unique `root_source_id` values. Secondary/derived sources (e.g., `SRC-NEWS-001 → SRC-MUN-001` or `SRC-AGG-001 → SRC-NEWS-002 → SRC-MUN-003`) are listed under `discounted_derived_sources` in the explanation rather than inflating corroboration.

5. **Temporal Overlap vs. Historical State Progression (`intervals_overlap`, Tests 005 & 006)**
   - Peer claims on `(subject_entity_id, predicate)` with incompatible categorical or out-of-tolerance numeric values (`water_level_m` tolerance `±0.15 m`) are checked for half-open interval intersection `[valid_from, valid_to)`.
   - **Overlapping incompatible claims** → `CONTRADICTED` (linking contradicting observations for side-by-side analyst inspection).
   - **Non-overlapping sequential claims** (e.g., `[06:00, 10:00)` `OPEN` followed by `[10:00, 18:00)` `RESTRICTED_HEAVY_VEHICLES`) → classified as legitimate temporal progression, allowing both claims to be `SUPPORTED`.

6. **Configurable Freshness / Staleness**
   - Active claims whose latest supporting observation age exceeds the property freshness window (`water_level_m`: `6h`, `precipitation_rate_mm_h`: `4h`, `operational_status`: `18h`) relative to `reference_time_utc` are marked `UNCERTAIN` with `is_stale = True`.

7. **Single-Origin Differentiation**
   - `≥ 2` independent root sources (no contradictions, not stale) → `SUPPORTED`.
   - `1` direct institutional/sensor root source (`SENSOR_TELEMETRY`, `MUNICIPAL_REPORT`, `FIELD_INSPECTION`) → `SUPPORTED (single primary origin)`.
   - `1` root source accessed **only** via indirect derived reporting (`derivation_depth > 0`, no direct root observation) → `UNCERTAIN (indirect derivation only)`.
   - `1` uncorroborated public source (`PUBLIC_REPORT`) → `UNREVIEWED`.
