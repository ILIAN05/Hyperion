"""WGS84 coordinate validation, GeoJSON geometry parsing, centroid/bbox computation, and distance."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

SUPPORTED_GEOJSON_TYPES = {"Point", "LineString", "Polygon", "MultiPoint", "MultiLineString", "MultiPolygon"}


class GeospatialValidationError(ValueError):
    """Raised when geographical coordinates or GeoJSON structures violate WGS84 constraints."""


@dataclass(frozen=True)
class GeometrySummary:
    geometry_geojson: dict[str, Any]
    centroid_lat: float
    centroid_lon: float
    bbox_min_lat: float
    bbox_min_lon: float
    bbox_max_lat: float
    bbox_max_lon: float


def validate_lat_lon(latitude: float, longitude: float) -> tuple[float, float]:
    """Validate WGS84 latitude [-90, 90] and longitude [-180, 180]."""
    if isinstance(latitude, bool) or isinstance(longitude, bool):
        raise GeospatialValidationError("Latitude and longitude must be numeric values.")
    try:
        lat = float(latitude)
        lon = float(longitude)
    except (TypeError, ValueError) as exc:
        raise GeospatialValidationError(f"Invalid coordinate numbers: {exc}") from exc

    if math.isnan(lat) or math.isnan(lon) or math.isinf(lat) or math.isinf(lon):
        raise GeospatialValidationError("Coordinates cannot be NaN or infinite.")
    if not (-90.0 <= lat <= 90.0):
        raise GeospatialValidationError(f"Latitude {lat} is outside valid WGS84 [-90, 90] range.")
    if not (-180.0 <= lon <= 180.0):
        raise GeospatialValidationError(
            f"Longitude {lon} is outside valid WGS84 [-180, 180] range."
        )
    return round(lat, 6), round(lon, 6)


def point_to_geojson(latitude: float, longitude: float) -> dict[str, Any]:
    lat, lon = validate_lat_lon(latitude, longitude)
    return {"type": "Point", "coordinates": [lon, lat]}


def _collect_lon_lat_pairs(coords: Any, geom_type: str) -> list[tuple[float, float]]:
    if not isinstance(coords, (list, tuple)):
        raise GeospatialValidationError(f"Coordinates for {geom_type} must be an array.")

    pairs: list[tuple[float, float]] = []

    def _extract_pair(item: Any) -> tuple[float, float]:
        if not isinstance(item, (list, tuple)) or len(item) < 2:
            raise GeospatialValidationError(f"Invalid [lon, lat] position: {item!r}")
        lon_raw, lat_raw = item[0], item[1]
        lat, lon = validate_lat_lon(lat_raw, lon_raw)
        return (lon, lat)

    if geom_type == "Point":
        pairs.append(_extract_pair(coords))
    elif geom_type in {"LineString", "MultiPoint"}:
        min_len = 2 if geom_type == "LineString" else 1
        if len(coords) < min_len:
            raise GeospatialValidationError(
                f"{geom_type} requires at least {min_len} position(s)."
            )
        for pos in coords:
            pairs.append(_extract_pair(pos))
    elif geom_type in {"Polygon", "MultiLineString"}:
        if len(coords) < 1:
            raise GeospatialValidationError(f"{geom_type} requires at least 1 ring/line.")
        for ring in coords:
            if not isinstance(ring, (list, tuple)):
                raise GeospatialValidationError(f"Invalid ring in {geom_type}.")
            min_ring = 4 if geom_type == "Polygon" else 2
            if len(ring) < min_ring:
                raise GeospatialValidationError(
                    f"{geom_type} ring requires at least {min_ring} positions."
                )
            ring_pairs = [_extract_pair(pos) for pos in ring]
            if geom_type == "Polygon" and ring_pairs[0] != ring_pairs[-1]:
                raise GeospatialValidationError(
                    "GeoJSON Polygon linear ring must be closed (first position == last position)."
                )
            pairs.extend(ring_pairs)
    elif geom_type == "MultiPolygon":
        if len(coords) < 1:
            raise GeospatialValidationError("MultiPolygon requires at least 1 polygon.")
        for poly in coords:
            pairs.extend(_collect_lon_lat_pairs(poly, "Polygon"))
    else:
        raise GeospatialValidationError(f"Unsupported GeoJSON geometry type: {geom_type!r}")

    return pairs


def validate_and_summarise_geojson(geometry: dict[str, Any]) -> GeometrySummary:
    """Validate a GeoJSON geometry object and compute centroid and bounding box."""
    if not isinstance(geometry, dict):
        raise GeospatialValidationError("GeoJSON geometry must be a JSON object.")
    geom_type = geometry.get("type")
    if geom_type not in SUPPORTED_GEOJSON_TYPES:
        raise GeospatialValidationError(
            f"Unsupported GeoJSON geometry type {geom_type!r}; supported: {sorted(SUPPORTED_GEOJSON_TYPES)}"
        )
    coords = geometry.get("coordinates")
    pairs = _collect_lon_lat_pairs(coords, geom_type)
    if not pairs:
        raise GeospatialValidationError("Geometry contains no coordinate positions.")

    lons = [p[0] for p in pairs]
    lats = [p[1] for p in pairs]

    # For closed polygons, exclude the duplicate closing vertex when averaging centroid
    centroid_points = pairs[:-1] if (geom_type == "Polygon" and len(pairs) > 1) else pairs
    avg_lon = round(sum(p[0] for p in centroid_points) / len(centroid_points), 6)
    avg_lat = round(sum(p[1] for p in centroid_points) / len(centroid_points), 6)

    return GeometrySummary(
        geometry_geojson={"type": geom_type, "coordinates": coords},
        centroid_lat=avg_lat,
        centroid_lon=avg_lon,
        bbox_min_lat=min(lats),
        bbox_min_lon=min(lons),
        bbox_max_lat=max(lats),
        bbox_max_lon=max(lons),
    )


def haversine_distance_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Return great-circle distance in metres between two WGS84 coordinates."""
    earth_radius_m = 6_371_000.0
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)
    a = (
        math.sin(d_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2.0) ** 2
    )
    return 2.0 * earth_radius_m * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
