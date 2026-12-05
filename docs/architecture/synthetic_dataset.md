# Synthetic Demonstration Dataset — Valderen-aan-de-Demer

Located under `data/synthetic/`. Strictly fictional, civilian, and free of personal or sensitive infrastructure records.

## Scenario Context
Simulated autumn high-water response on `2026-11-14` (`reference_time_utc = 2026-11-14T12:00:00Z`) in the fictional municipality of **Valderen-aan-de-Demer** along the fictional **Valder River** (`50.94°N–50.98°N, 4.74°E–4.82°E`).

## Inventory Summary
- **12 Sources (`sources.json`)**: Hydrological & weather telemetry networks, municipal civil engineering, civil protection field & drone teams, road patrol, public traffic & hotline feeds, plus 3 derived media/aggregator sources (`SRC-NEWS-001`, `SRC-NEWS-002`, and depth-2 `SRC-AGG-001`).
- **25 Entities (`entities_infrastructure.geojson`)**: 1 river (`LineString`), 4 bridges (`Point`), 4 roads (`LineString`), 5 water-level sensors (`Point`), 3 weather stations (`Point`), 4 flood-area polygons (`Polygon`), and 4 response/pumping facilities (`Point`).
- **48 Observations (`observations_telemetry.csv`)**: Multi-unit sensor & inspection observations (`cm`, `m`, `mm/h`, `km/h`, `degC`, `t`, `UNKNOWN`) generating 25 observation-backed claims.
- **20 Relationships, 7 Events, 2 Ambiguous Entity Matches, 1 Hypothetical Claim, 1 Seeded Human Review (`municipal_and_public_reports.json`)**.
- **Invalid Test File (`invalid_samples_test.csv`)**: 3 malformed rows (blank `entity_ref`, invalid ISO timestamp, out-of-range latitude `195.0`) + 1 valid row for verifying Acquisition validation reporting.

## Built-In Analytical Demonstration Cases

| Case | Records | Expected Behaviour |
| :--- | :--- | :--- |
| **Contradiction + Derived Echo** | `ENT-BRG-001` (`CLM-BRG001-CLOSED` vs `CLM-BRG001-OPEN`) | `SRC-MUN-001` (`CLOSED`) + derived `SRC-NEWS-001` (`CLOSED`) count as **1** root source; overlaps `SRC-PUB-001` (`OPEN`) → both `CONTRADICTED`. |
| **Quantitative Contradiction** | `ENT-SEN-002` (`442 cm` = `4.42 m` vs `3.70 m`) | `0.72 m` discrepancy exceeds `0.15 m` stage tolerance during `[11:00Z, 13:00Z]` → `CONTRADICTED`. |
| **Historical Change (Not Contradiction)** | `ENT-BRG-002` (`06:00–10:00 OPEN`, `10:00–18:00 RESTRICTED`) | Non-overlapping sequential intervals → both `SUPPORTED`. |
| **Independent Corroboration** | `ENT-BRG-003` (`SRC-MUN-002` + `SRC-DRN-001`) & `ENT-FLD-001` (`35 cm` + `0.35 m`) | Two distinct root sources normalise to identical propositions → `SUPPORTED`. |
| **Outdated / Stale Telemetry** | `ENT-SEN-004` (`OBS-012` at `2026-11-12T22:00Z`) | 38 hours old (`> 6h` threshold) → `UNCERTAIN` (`is_stale = True`). |
| **Multi-Hop Derived Only** | `ENT-FAC-003` (`SRC-AGG-001 → SRC-NEWS-002 → SRC-MUN-003`) | Depth-2 secondary claim with no direct root observation → `UNCERTAIN`. |
| **Explicit Missing Value** | `ENT-RD-004` (`load_limit_tonnes = UNKNOWN`) | Preserved explicitly as `UNCERTAIN` (`is_unknown = True`). |
| **Unsupported Hypothesis** | `ENT-FLD-003` (`CLM-HYP-SPILLWAY-CAP`) | Zero linked observations → flagged explicitly in explanation. |
| **Ambiguous Entity Match** | `"West Valder River Crossing"`, `"Valderen Valley Gauge"` | Queued in `ambiguous_entity_matches` (`PENDING_REVIEW`) rather than auto-merged. |
| **Human Review & Withdrawal** | `ENT-BRG-004` (`CLM-BRG004-DEBRIS`, `REV-SEED-001`) | `WITHDRAWN` with preserved previous state in `review_audit_records`. |
