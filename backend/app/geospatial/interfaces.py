"""Future integration boundaries for sovereign Earth Observation and PostGIS backends (Section 17).

These protocols establish typed contracts for future modules (Copernicus Data Space Ecosystem,
SpatioTemporal Asset Catalogs [STAC], Cloud Optimized GeoTIFF [COG], and PostGIS spatial queries)
without introducing premature dependencies into Prototype 001.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Protocol


@dataclass(frozen=True)
class BoundingBoxWGS84:
    min_lon: float
    min_lat: float
    max_lon: float
    max_lat: float


@dataclass(frozen=True)
class STACItemDescriptor:
    """Minimal STAC 1.0 item representation for Earth Observation scene discovery."""

    item_id: str
    collection: str
    platform: str  # e.g., "sentinel-1b", "sentinel-2b"
    acquired_at: datetime
    bbox: BoundingBoxWGS84
    geometry_geojson: dict[str, Any]
    cog_asset_hrefs: dict[str, str]
    licence: str


class STACCatalogProvider(Protocol):
    """Protocol for querying STAC endpoints (e.g., Copernicus Data Space Ecosystem STAC API)."""

    def search_scenes(
        self,
        bbox: BoundingBoxWGS84,
        start_time: datetime,
        end_time: datetime,
        collections: list[str] | None = None,
        limit: int = 20,
    ) -> list[STACItemDescriptor]: ...


class CloudOptimizedGeoTIFFReader(Protocol):
    """Protocol for reading windowed raster metadata/tiles from Cloud Optimized GeoTIFFs."""

    def read_metadata(self, href: str) -> dict[str, Any]: ...

    def sample_point_value(
        self, href: str, latitude: float, longitude: float, band: int = 1
    ) -> float | None: ...


class SpatialIndexAdapter(Protocol):
    """Abstraction allowing SQLite bounding-box queries to swap cleanly to PostGIS ST_Intersects."""

    def find_entities_within_bbox(self, bbox: BoundingBoxWGS84) -> list[str]: ...
