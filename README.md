# SOVEREIGN INTELLIGENCE

**Intelligence Fusion Engine — Prototype 001 (`v0.0.1`)**

> **Observe. Understand. Anticipate.**
>
> *Experimental Civilian Proof of Concept · Synthetic Non-Personal Dataset Only*

---

## 1. Founding Vision

**SOVEREIGN INTELLIGENCE** (*Hyperion*) is an engineering initiative building the technological foundation for an independent Belgian and European intelligence and space technology platform.

Rather than creating a decorative business dashboard or wrapping third-party cloud APIs, this repository establishes a **local-first, epistemically rigorous Intelligence Fusion Engine (IFE)** capable of transforming heterogeneous raw observations into auditable, spatiotemporally grounded understanding—while preserving uncertainty, source lineage, and human oversight.

### Prototype 001 Scope
Prototype `v0.0.1` demonstrates end-to-end civilian multi-source fusion on a deterministic synthetic flood-management scenario (**Municipality of Valderen-aan-de-Demer**):

1. **Collect** heterogeneous CSV, JSON, GeoJSON, and manual observations with byte-integrity hashing, duplicate guards, and row-level validation reporting.
2. **Normalise** timestamps (UTC), physical units (`cm → m`, `km/h → m/s`, `mm/h`, `degC`), and explicit `UNKNOWN` missing values while preserving original raw strings.
3. **Connect** observations to persistent World Model entities without silently merging ambiguous references.
4. **Contextualise** entities, flood-zone polygons, river reaches, and events in WGS84 space and dual-clock time (`observed_at` vs `ingested_at`).
5. **Compare & Verify** propositions deterministically—discounting derived/reposted sources (`parent_source_id` DAG), separating sequential historical transitions from overlapping contradictions, flagging stale sensor data, and routing conflicts to human review with append-only audit trails.
6. **Present** the unified world model through an integrated analytical workstation (CesiumJS 3D Globe, Cytoscape.js Knowledge Graph, Dual-Clock Timeline, and Evidence & Verification Workspace).

---

## 2. Six-Layer Architecture Overview

```text
┌────────────────────────────────────────────────────────────────────────────┐
│ Layer F — Integrated Workstation Interface (React + TS + Cesium + Cyto)   │
├────────────────────────────────────────────────────────────────────────────┤
│ Layer E — Analysis Engine (Search, Multi-Facet Filter, Graph, Briefings)  │
├────────────────────────────────────────────────────────────────────────────┤
│ Layer D — Evidence & Verification Engine (Lineage DAG, Temporal, Reviews) │
├────────────────────────────────────────────────────────────────────────────┤
│ Layer C — Dynamic World Model (Entities ≠ Observations ≠ Versioned Claims)│
├────────────────────────────────────────────────────────────────────────────┤
│ Layer B — Normalisation (ISO-8601 UTC, SI Units, Explicit UNKNOWNs)       │
├────────────────────────────────────────────────────────────────────────────┤
│ Layer A — Acquisition (CSV / JSON / GeoJSON / Manual + SHA-256 Guard)     │
└────────────────────────────────────────────────────────────────────────────┘
```

Detailed architectural documents live in [`docs/`](./docs/):
- **Vision & Research**: [`docs/vision/founding_vision.md`](./docs/vision/founding_vision.md), [`docs/research/verification_and_fusion_principles.md`](./docs/research/verification_and_fusion_principles.md)
- **System & Data Architecture**:
  - [`docs/architecture/system_overview.md`](./docs/architecture/system_overview.md)
  - [`docs/architecture/database_schema.md`](./docs/architecture/database_schema.md)
  - [`docs/architecture/api_reference.md`](./docs/architecture/api_reference.md)
  - [`docs/architecture/verification_rules.md`](./docs/architecture/verification_rules.md)
  - [`docs/architecture/synthetic_dataset.md`](./docs/architecture/synthetic_dataset.md)
  - [`docs/architecture/security_assumptions.md`](./docs/architecture/security_assumptions.md)
  - [`docs/architecture/roadmap.md`](./docs/architecture/roadmap.md)
- **Architecture Decision Records (ADRs)**: [`docs/decisions/`](./docs/decisions/) (`ADR-001` through `ADR-005`)

---

## 3. Technology Stack & Dependency Licences

| Layer | Technology | Licence | Selection Rationale |
| :--- | :--- | :--- | :--- |
| **Backend API** | Python 3.12+, FastAPI, Uvicorn | MIT / BSD-3 | High-clarity typed REST endpoints with automatic OpenAPI 3.1 docs. |
| **Validation** | Pydantic v2 | MIT | Strict schema validation (`extra="forbid"`) at acquisition and API boundaries. |
| **Persistence** | SQLAlchemy 2.0 + SQLite 3 | MIT / Public Domain | Zero-daemon ACID storage with foreign-key enforcement and clean PostgreSQL/PostGIS portability. |
| **Testing** | Pytest + HTTPX | MIT / BSD-3 | Deterministic domain unit tests and full ASGI/SQLite acceptance tests. |
| **Frontend UI** | React 18 + TypeScript 5 + Vite 6 | MIT / Apache-2.0 | Synchronised multi-panel analytical workstation state and fast ES builds. |
| **3D Geospatial** | CesiumJS (`Ion-Free` mode) | Apache-2.0 | Open WGS84 3D globe rendering GeoJSON polygons/polylines/markers without paid Cesium ion keys. |
| **Knowledge Graph** | Cytoscape.js | MIT | Interactive multi-typed network analysis for entities, claims, sources, and derivation chains. |
| **Styling** | Vanilla CSS (`workstation.css`) | Project | Zero-dependency dark navy/charcoal intelligence workstation design tokens. |

---

## 4. Prerequisites

- **Python**: `3.11` or `3.12+` (`python3 --version`)
- **Node.js & npm**: Node `20+` or `22+` and `npm 10+` (`node --version && npm --version`)
- **No external accounts, cloud databases, Docker daemons, or API tokens are required.**

---

## 5. Exact Installation Instructions

Clone the repository and install backend and frontend dependencies from the repository root (`Hyperion/`):

```bash
# 1. Create and activate a local Python virtual environment
python3 -m venv .venv
source .venv/bin/activate

# 2. Install Python backend & test dependencies
python3 -m pip install --upgrade pip
python3 -m pip install -r backend/requirements.txt

# 3. Install Frontend dependencies (React, Vite, CesiumJS, Cytoscape.js, TypeScript)
cd frontend
npm install
cd ..

# 4. (Optional) Copy default environment configuration
cp .env.example .env
```

---

## 6. Initialise, Seed, and Reset the Synthetic Database

From the repository root (with `.venv` activated):

```bash
# Deterministically initialise (or wipe and re-seed) the SQLite database
PYTHONPATH=. python3 scripts/seed_demo.py --reset
```

Expected output:
```json
{
  "database_url": "sqlite:///.../backend/data_runtime/sovereign_ife.db",
  "reset_performed": true,
  "seed_summary": {
    "sources": 12,
    "entities": 25,
    "observations": 48,
    "relationships": 20,
    "events": 7
  }
}
```
*(You can also trigger a deterministic reset live from the UI under **Settings → Reset & Re-Seed Synthetic Database** or via `POST http://127.0.0.1:8000/api/system/reset`.)*

---

## 7. Launch the Backend and Frontend

Run the backend and frontend in two separate terminals (both bind strictly to `127.0.0.1` by default):

### Terminal 1 — Backend API (`http://127.0.0.1:8000`)
```bash
source .venv/bin/activate
./scripts/run_backend.sh
# Equivalent explicit command:
# PYTHONPATH=. python3 -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --reload
```
- Interactive OpenAPI Docs: `http://127.0.0.1:8000/api/docs`
- Health Check: `http://127.0.0.1:8000/api/health`

### Terminal 2 — Frontend Workstation (`http://127.0.0.1:5173`)
```bash
./scripts/run_frontend.sh
# Equivalent explicit command:
# cd frontend && npm run dev -- --host 127.0.0.1 --port 5173
```
Open `http://127.0.0.1:5173` in a modern WebGL-capable desktop browser.

---

## 8. Run Automated Tests, Type Checks & Production Build

From the repository root (with `.venv` activated):

```bash
# Run all backend domain + end-to-end Acceptance Tests (Tests 001–010)
PYTHONPATH=. pytest -v

# Run Python lint & static type verification (if ruff/mypy installed)
ruff check backend scripts tests
mypy --ignore-missing-imports backend scripts tests

# Run Frontend TypeScript strict check and production Vite + CesiumJS bundle build
cd frontend
npm run typecheck
npm run build
```

---

## 9. Troubleshooting

- **Frontend displays `Backend API Unavailable`**:
  Ensure `uvicorn` is running on `127.0.0.1:8000` (`curl http://127.0.0.1:8000/api/health`). Vite proxies `/api` to `http://127.0.0.1:8000`.
- **Offline / Air-Gapped Basemap Tiles**:
  If `tile.openstreetmap.org` is unreachable or blocked by a firewall, `CesiumGlobeView` automatically switches to its built-in **Offline WGS84 Tactical Grid** basemap so 3D terrain rotation, GeoJSON polygons, polylines, markers, and `flyTo` continue working seamlessly.
- **Headless / Disabled WebGL Browser**:
  If WebGL context creation fails, the Global View automatically renders an interactive **2D Basin SVG Tactical Projection** backed by the exact same `/api/entities` records.
- **Port Already in Use**:
  Override `IFE_PORT=8001` when starting the backend and set `VITE_API_BASE_URL=http://127.0.0.1:8001/api` in `.env`.

---

## 10. Known Limitations (Prototype 001 / `v0.0.1`)

1. **Single-User Local Security Posture**: Services bind to `127.0.0.1` without user authentication/RBAC; multi-user operational deployment requires OIDC/mTLS, role-based review permissions, and encrypted PostgreSQL/PostGIS storage (documented in [`docs/architecture/security_assumptions.md`](./docs/architecture/security_assumptions.md)).
2. **Spatial Indexing**: Local SQLite stores validated WGS84 GeoJSON + indexed bounding-box coordinates rather than native R-Tree/PostGIS `ST_Intersects` operators (prepared behind `SpatialIndexAdapter`).
3. **Deterministic Entity Matching Scope**: Entity resolution relies on canonical IDs, slugs, registered aliases, and token/Haversine proximity queues rather than statistical record linkage; all uncertain candidates are routed to human review.
4. **Earth Observation & Local AI Extensions**: Protocol interfaces for Copernicus STAC, Cloud Optimized GeoTIFFs, and local evidence-linked AI synthesis are defined as clean boundaries (`geospatial/interfaces.py`, `analysis/interfaces.py`) for Prototype 002+.
