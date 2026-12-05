# AGENTS.md — Persistent Engineering Instructions

This repository houses **SOVEREIGN INTELLIGENCE** (*Hyperion — Intelligence Fusion Engine, Prototype 001 / v0.0.1*). It is developed collaboratively by human engineers and autonomous coding agents (including Google Antigravity and OpenAI Codex).

Every contributor and agent **must** adhere to these architectural, epistemic, and security rules before modifying code.

---

## 1. Mission & Civilian Scope Boundary

- **Purpose**: Civilian, local-first multi-source information integration, world-model representation, geospatial/temporal contextualisation, and deterministic evidence verification.
- **Observe. Understand. Anticipate.**
- **Strict Red Lines**: Never implement military targeting, individual surveillance, personal profiling, operational tracking of individuals, automated internet scraping at scale, or autonomous consequential decision-making.
- **Synthetic Data Labelling**: Prototype datasets are strictly synthetic and non-personal. Never label synthetic records as live operational feeds in the UI or API responses.

---

## 2. Six-Layer Intelligence Fusion Engine (IFE) Architecture

Preserve strict module boundaries across `backend/app/`:

1. **Layer A — Acquisition (`backend/app/acquisition/`)**:
   - Ingests CSV, JSON, GeoJSON, and manual observations.
   - Enforces file size (`IFE_MAX_IMPORT_BYTES`) and format validation.
   - Computes SHA-256 content digests to prevent silent duplicate source imports while noting that **content integrity hashes verify byte identity, never factual truth**.
2. **Layer B — Normalisation (`backend/app/normalisation/`)**:
   - Converts timestamps to explicit ISO-8601 UTC, standardises units (`cm -> m`, `km/h -> m/s`, etc.) and canonical property/type codes, and preserves raw input strings alongside normalised values.
   - Represents missing values explicitly (`is_unknown=True` / `UNKNOWN`) rather than coercing to `0` or empty strings.
3. **Layer C — Dynamic World Model (`backend/app/world_model/`, `backend/app/models/`)**:
   - **Epistemic Separation**: Distinguish an *Entity* existing in the world from an *Observation* recorded by a sensor/report and a *Claim* asserted about an entity property over a validity interval.
   - Incoming claims **never** silently overwrite entity truth or previous claims.
   - Entity resolution is deterministic; ambiguous spatial/alias matches are recorded in `ambiguous_entity_matches` for human review rather than auto-merged.
4. **Layer D — Evidence & Verification Engine (`backend/app/verification/`)**:
   - Deterministic, rule-based evaluation only (`UNREVIEWED`, `SUPPORTED`, `CONTRADICTED`, `UNCERTAIN`, `WITHDRAWN`).
   - **Never** invent arbitrary floating-point "confidence percentages" pretending to be calibrated probabilities.
   - Traverse `parent_source_id` lineage (`root_source_id`) so derived/reposted sources are never counted as independent corroboration.
   - Distinguish **temporal progression** (non-overlapping `valid_from`/`valid_to` intervals) from **unresolved contradictions** (overlapping validity intervals with incompatible values).
   - Human reviews must append immutable `ReviewAuditRecord` entries recording actor, timestamp, reason, `previous_state`, and `new_state`.
5. **Layer E — Analysis (`backend/app/analysis/`)**:
   - Provides multi-facet search, k-hop neighbourhood extraction, contradiction queues, recent change detection, and deterministic template-based evidence-linked summaries without requiring an LLM.
6. **Layer F — Integrated Interface (`frontend/src/`)**:
   - React + TypeScript + Vite + CesiumJS (3D Globe) + Cytoscape.js (Knowledge Graph) + Vanilla CSS workstation design system.
   - All views consume the unified `/api/*` backend; never hardcode mock records or static metrics in frontend components.
   - CesiumJS must operate **without** a paid Cesium ion token (`Ion.defaultAccessToken = ""`), with graceful fallback to local grid imagery or 2D SVG projection when offline or without WebGL.

---

## 3. Technology Stack & Persistence Rules

- **Backend**: Python 3.12+, FastAPI, Pydantic v2, SQLAlchemy 2.0 (`Mapped` / `mapped_column`), SQLite (local default), Pytest.
- **Database Portability**: Keep SQLAlchemy models compatible with PostgreSQL + PostGIS (store WKT/GeoJSON cleanly behind `geospatial/` helpers; avoid SQLite-only SQL functions in business queries; enforce `PRAGMA foreign_keys=ON` on SQLite connections).
- **No Infrastructure Bloat**: Do not add Neo4j, Redis, Kubernetes, OpenSearch, or paid SaaS SDKs unless explicitly approved via a new ADR in `docs/decisions/`.
- **Styling**: Maintain the bespoke CSS token design system in `frontend/src/styles/workstation.css` (dark navy/charcoal palette, restrained semantic teal/amber/red statuses, high analytical density, zero decorative fluff).

---

## 4. Development & Verification Commands

### Backend (from repository root)
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements.txt

# Seed / reset deterministic synthetic flood scenario
PYTHONPATH=. python3 scripts/seed_demo.py --reset

# Run automated tests
PYTHONPATH=. pytest -v

# Start API server (bound to 127.0.0.1:8000)
PYTHONPATH=. uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --reload
```

### Frontend (from `frontend/`)
```bash
cd frontend
npm install
npm run typecheck
npm run build
npm run dev -- --host 127.0.0.1 --port 5173
```

---

## 5. Quality & Change Discipline

1. Every schema or verification rule change must include corresponding `pytest` tests in `tests/`.
2. Never delete historical claims or `review_audit_records`; state transitions are append-only/versioned.
3. Document major design changes as numbered ADRs under `docs/decisions/ADR-XXX-*.md` and update `CHANGELOG.md`.
4. Bind local servers to `127.0.0.1` by default and keep CORS restricted to configured local origins.
