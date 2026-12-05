# ADR-005: SQLite-to-PostgreSQL/PostGIS Persistence Boundary

- **Status**: Accepted
- **Date**: 2026-12-04
- **Context**: SQLite is ideal for a zero-configuration local prototype, whereas future multi-analyst and satellite EO workloads require PostgreSQL + PostGIS spatial indexing.

## Decision

1. Use standard **SQLAlchemy 2.0** declarative mappings (`JSON`, `String`, `Float`, `DateTime(timezone=True)`, `Boolean`, `Integer`, `Text`) with explicit `ForeignKey`, `UniqueConstraint`, `CheckConstraint`, and `Index` definitions portable across SQLite 3.45+ and PostgreSQL 16+.
2. Store canonical WGS84 GeoJSON geometries (`geometry_geojson`) alongside precomputed bounding-box coordinates (`centroid_lat`, `centroid_lon`, `bbox_min_lat`, `bbox_min_lon`, `bbox_max_lat`, `bbox_max_lon`) validated by `backend/app/geospatial/validators.py`.
3. Enable `PRAGMA foreign_keys=ON` automatically via SQLAlchemy engine connect hooks whenever the dialect is `sqlite`.
4. Isolate future raster/EO catalogue protocols (`STAC`, `COG`, `PostGIS` native `GEOMETRY(Geometry, 4326)` columns) behind `backend/app/geospatial/interfaces.py`.

## Consequences
- Local spatial filtering uses indexed bounding-box columns + exact geometry validation in SQLite today and maps cleanly to `GIST` PostGIS indexes when migrating `IFE_DATABASE_URL` to PostgreSQL.
