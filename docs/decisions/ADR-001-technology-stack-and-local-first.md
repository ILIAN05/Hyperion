# ADR-001: Local-First Technology Stack and Dependency Selection

- **Status**: Accepted
- **Date**: 2026-12-04
- **Context**: Prototype 001 / v0.0.1 of the Intelligence Fusion Engine (IFE) requires a modular, extensible, local-first software foundation with zero mandatory paid SaaS dependencies, zero mandatory cloud services, and clear pathways toward enterprise geospatial scale.

## Decision

We adopt the following stack:

### Backend
- **Python 3.12+**: Mature ecosystem for geospatial processing, scientific data normalisation, and deterministic analytical pipelines.
- **FastAPI**: High-clarity ASGI REST framework with automatic OpenAPI 3.1 generation and native Pydantic integration.
- **Pydantic v2**: Strict input/output schema validation, structural constraints, and explicit error reporting at system boundaries.
- **SQLAlchemy 2.0**: Strongly typed ORM and SQL Core (`Mapped`, `mapped_column`, `select`) enabling identical domain persistence over local SQLite today and PostgreSQL/PostGIS later.
- **SQLite 3**: Zero-daemon embedded relational store enforcing `PRAGMA foreign_keys = ON` and transactional ACID semantics for single-node development.
- **Pytest**: Expressive fixture-driven testing across pure domain rules and full HTTP/DB persistence flows.

### Frontend
- **React 18 + TypeScript 5**: Strongly typed component architecture suitable for synchronised multi-view analytical state (Globe, Knowledge Graph, Timeline, Evidence Inspector).
- **Vite 6**: Fast ES-module dev server and deterministic production bundler.
- **CesiumJS**: Industry-standard open-source 3D globe and WGS84 GeoJSON engine capable of running without Cesium ion tokens.
- **Cytoscape.js**: Mature graph theory and interactive network visualisation library supporting heterogeneous node/edge styling and programmatic filtering.
- **Vanilla CSS Design System (`workstation.css`)**: Zero-runtime-overhead custom CSS variables providing precise control over information density, typography, and semantic alert colours without utility-class clutter.

## Explicitly Deferred Infrastructure
Neo4j, Redis, OpenSearch, Kubernetes, and mandatory LLM APIs are excluded in v0.0.1 to prevent operational bloat while core epistemic and verification models are validated.

## Consequences
- Every developer can run the complete stack locally on `127.0.0.1` without external accounts or keys.
- Clean separation between domain logic (`normalisation`, `verification`, `analysis`) and infrastructure (`models`, `api`) keeps unit tests fast and deterministic.
