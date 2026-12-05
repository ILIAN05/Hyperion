"""Layer A Acquisition parsers, validators, content integrity hashing, and duplicate guards.

Validates external CSV, JSON, and GeoJSON payloads against strict structural and WGS84
constraints without executing embedded instructions. Reports row/item-level validation
errors explicitly.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from backend.app.core.enums import EntityType, SourceType
from backend.app.geospatial.validators import (
    GeospatialValidationError,
    point_to_geojson,
    validate_and_summarise_geojson,
)
from backend.app.normalisation.normaliser import (
    NormalisationError,
    NormalisedObservationValue,
    normalise_observation_value,
    normalise_timestamp_utc,
)

ALLOWED_IMPORT_FORMATS = {"csv", "json", "geojson"}
VALID_ENTITY_TYPES = {e.value for e in EntityType}
VALID_SOURCE_TYPES = {s.value for s in SourceType}


class AcquisitionRejectError(ValueError):
    """Raised when an entire payload exceeds size limits or is structurally unreadable."""


@dataclass(frozen=True)
class ValidationIssue:
    row_or_item: str
    field: str | None
    message: str


@dataclass(frozen=True)
class ParsedEntityCandidate:
    external_id: str | None
    name: str
    entity_type: str
    description: str
    aliases: list[str]
    properties: dict[str, Any]
    geometry_geojson: dict[str, Any] | None
    centroid_lat: float | None
    centroid_lon: float | None


@dataclass(frozen=True)
class ParsedObservationCandidate:
    external_id: str | None
    entity_ref: str
    entity_type_hint: str | None
    latitude: float | None
    longitude: float | None
    source_id_override: str | None
    observed_at: datetime
    normalised: NormalisedObservationValue
    quality_notes: str | None
    create_claim: bool
    valid_from: datetime | None
    valid_to: datetime | None
    fingerprint: str


@dataclass
class ParsedImportBatch:
    format_name: str
    content_hash: str
    entities: list[ParsedEntityCandidate] = field(default_factory=list)
    observations: list[ParsedObservationCandidate] = field(default_factory=list)
    errors: list[ValidationIssue] = field(default_factory=list)


def compute_content_hash(payload: bytes) -> str:
    """Compute SHA-256 hex digest of raw bytes (integrity check relative to recorded version)."""
    return hashlib.sha256(payload).hexdigest()


def compute_observation_fingerprint(
    source_key: str,
    entity_ref: str,
    observed_at_iso: str,
    observed_property: str,
    observed_value: str,
) -> str:
    canonical = f"{source_key}|{entity_ref.strip().lower()}|{observed_at_iso}|{observed_property}|{observed_value}"
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def enforce_payload_limits(payload: bytes, fmt: str, max_bytes: int) -> str:
    fmt_clean = fmt.strip().lower().lstrip(".")
    if fmt_clean not in ALLOWED_IMPORT_FORMATS:
        raise AcquisitionRejectError(
            f"Unsupported import format {fmt!r}. Permitted formats: {sorted(ALLOWED_IMPORT_FORMATS)}."
        )
    if len(payload) == 0:
        raise AcquisitionRejectError("Import payload is empty (0 bytes).")
    if len(payload) > max_bytes:
        raise AcquisitionRejectError(
            f"Import payload size ({len(payload)} bytes) exceeds maximum limit ({max_bytes} bytes)."
        )
    try:
        return payload.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise AcquisitionRejectError(f"Payload must be valid UTF-8 text: {exc}") from exc


def parse_csv_observations(
    payload: bytes,
    source_key: str,
    max_bytes: int = 5 * 1024 * 1024,
) -> ParsedImportBatch:
    """Parse tabular observation records from CSV with per-row error collection."""
    text = enforce_payload_limits(payload, "csv", max_bytes)
    content_hash = compute_content_hash(payload)
    batch = ParsedImportBatch(format_name="csv", content_hash=content_hash)

    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise AcquisitionRejectError("CSV file has no header row.")

    # Allow `entity_id` as alias for `entity_ref`
    headers = {h.strip() for h in reader.fieldnames if h}
    if "entity_ref" not in headers and "entity_id" not in headers:
        raise AcquisitionRejectError(
            "CSV header must include 'entity_ref' (or 'entity_id'), 'observed_at', and 'observed_property'."
        )
    if not {"observed_at", "observed_property"}.issubset(headers):
        raise AcquisitionRejectError(
            "CSV header must include 'observed_at' and 'observed_property'."
        )

    seen_in_file: set[str] = set()
    for idx, row in enumerate(reader, start=2):
        row_label = f"row:{idx}"
        entity_ref = (row.get("entity_ref") or row.get("entity_id") or "").strip()
        if not entity_ref:
            batch.errors.append(
                ValidationIssue(row_label, "entity_ref", "Missing entity reference.")
            )
            continue

        raw_ts = (row.get("observed_at") or "").strip()
        try:
            obs_dt = normalise_timestamp_utc(raw_ts)
        except NormalisationError as exc:
            batch.errors.append(ValidationIssue(row_label, "observed_at", str(exc)))
            continue

        raw_prop = (row.get("observed_property") or "").strip()
        raw_val = row.get("observed_value")
        raw_unit = row.get("unit") or row.get("measurement_unit")
        try:
            norm = normalise_observation_value(raw_prop, raw_val, raw_unit)
        except NormalisationError as exc:
            batch.errors.append(ValidationIssue(row_label, "observed_property", str(exc)))
            continue

        lat_val: float | None = None
        lon_val: float | None = None
        raw_lat = (row.get("latitude") or "").strip()
        raw_lon = (row.get("longitude") or "").strip()
        if raw_lat or raw_lon:
            try:
                geom = point_to_geojson(float(raw_lat), float(raw_lon))
                lon_val, lat_val = geom["coordinates"][0], geom["coordinates"][1]
            except (ValueError, GeospatialValidationError) as exc:
                batch.errors.append(ValidationIssue(row_label, "coordinates", str(exc)))
                continue

        valid_from_dt: datetime | None = None
        valid_to_dt: datetime | None = None
        try:
            if (row.get("valid_from") or "").strip():
                valid_from_dt = normalise_timestamp_utc(row["valid_from"])
            if (row.get("valid_to") or "").strip():
                valid_to_dt = normalise_timestamp_utc(row["valid_to"])
        except NormalisationError as exc:
            batch.errors.append(ValidationIssue(row_label, "validity_period", str(exc)))
            continue

        src_override = (row.get("source_id") or "").strip() or None
        effective_source_key = src_override or source_key
        fp = compute_observation_fingerprint(
            effective_source_key,
            entity_ref,
            obs_dt.isoformat(),
            norm.observed_property,
            norm.observed_value,
        )
        if fp in seen_in_file:
            batch.errors.append(
                ValidationIssue(
                    row_label,
                    "duplicate",
                    f"Duplicate observation within same CSV batch skipped ({entity_ref} / {norm.observed_property}).",
                )
            )
            continue
        seen_in_file.add(fp)

        create_claim_flag = (row.get("create_claim") or "true").strip().lower() not in {
            "0",
            "false",
            "no",
        }
        batch.observations.append(
            ParsedObservationCandidate(
                external_id=(row.get("id") or "").strip() or None,
                entity_ref=entity_ref,
                entity_type_hint=(row.get("entity_type") or "").strip().upper() or None,
                latitude=lat_val,
                longitude=lon_val,
                source_id_override=src_override,
                observed_at=obs_dt,
                normalised=norm,
                quality_notes=(row.get("quality_notes") or "").strip() or None,
                create_claim=create_claim_flag,
                valid_from=valid_from_dt or obs_dt,
                valid_to=valid_to_dt,
                fingerprint=fp,
            )
        )

    return batch


def parse_geojson_features(
    payload: bytes,
    max_bytes: int = 5 * 1024 * 1024,
) -> ParsedImportBatch:
    """Parse GeoJSON FeatureCollection into validated World Model entity candidates."""
    text = enforce_payload_limits(payload, "geojson", max_bytes)
    content_hash = compute_content_hash(payload)
    batch = ParsedImportBatch(format_name="geojson", content_hash=content_hash)

    try:
        doc = json.loads(text)
    except json.JSONDecodeError as exc:
        raise AcquisitionRejectError(f"Malformed GeoJSON JSON syntax: {exc}") from exc

    if not isinstance(doc, dict) or doc.get("type") != "FeatureCollection":
        raise AcquisitionRejectError("GeoJSON payload must have root type 'FeatureCollection'.")

    features = doc.get("features")
    if not isinstance(features, list):
        raise AcquisitionRejectError("GeoJSON FeatureCollection 'features' must be a list.")

    for idx, feat in enumerate(features):
        item_label = f"feature:{idx}"
        if not isinstance(feat, dict) or feat.get("type") != "Feature":
            batch.errors.append(
                ValidationIssue(item_label, "type", "Item is not a valid GeoJSON Feature.")
            )
            continue

        props = feat.get("properties") or {}
        if not isinstance(props, dict):
            batch.errors.append(
                ValidationIssue(item_label, "properties", "Feature properties must be an object.")
            )
            continue

        name = str(props.get("name") or "").strip()
        if not name:
            batch.errors.append(
                ValidationIssue(item_label, "properties.name", "Feature is missing 'name'.")
            )
            continue

        entity_type = str(props.get("entity_type") or "").strip().upper()
        if entity_type not in VALID_ENTITY_TYPES:
            batch.errors.append(
                ValidationIssue(
                    item_label,
                    "properties.entity_type",
                    f"Invalid entity_type {entity_type!r}; expected one of {sorted(VALID_ENTITY_TYPES)}.",
                )
            )
            continue

        geometry = feat.get("geometry")
        if geometry is None:
            batch.errors.append(
                ValidationIssue(item_label, "geometry", "GeoJSON Feature geometry is null.")
            )
            continue

        try:
            summary = validate_and_summarise_geojson(geometry)
        except GeospatialValidationError as exc:
            batch.errors.append(ValidationIssue(item_label, "geometry", str(exc)))
            continue

        ext_id = str(feat.get("id") or props.get("id") or "").strip() or None
        aliases_raw = props.get("aliases") or []
        aliases = [str(a).strip() for a in aliases_raw if str(a).strip()] if isinstance(aliases_raw, list) else []
        description = str(props.get("description") or "").strip()

        reserved_keys = {"id", "name", "entity_type", "description", "aliases"}
        extra_props = {k: v for k, v in props.items() if k not in reserved_keys}

        batch.entities.append(
            ParsedEntityCandidate(
                external_id=ext_id,
                name=name,
                entity_type=entity_type,
                description=description,
                aliases=aliases,
                properties=extra_props,
                geometry_geojson=summary.geometry_geojson,
                centroid_lat=summary.centroid_lat,
                centroid_lon=summary.centroid_lon,
            )
        )

    return batch


def parse_json_dataset(
    payload: bytes,
    source_key: str,
    max_bytes: int = 5 * 1024 * 1024,
) -> ParsedImportBatch:
    """Parse structured JSON import containing `entities` and/or `observations` arrays."""
    text = enforce_payload_limits(payload, "json", max_bytes)
    content_hash = compute_content_hash(payload)
    batch = ParsedImportBatch(format_name="json", content_hash=content_hash)

    try:
        doc = json.loads(text)
    except json.JSONDecodeError as exc:
        raise AcquisitionRejectError(f"Malformed JSON syntax: {exc}") from exc

    if isinstance(doc, list):
        doc = {"observations": doc}
    if not isinstance(doc, dict):
        raise AcquisitionRejectError("JSON dataset root must be an object or array of observations.")

    for idx, ent in enumerate(doc.get("entities") or []):
        label = f"entities[{idx}]"
        if not isinstance(ent, dict):
            batch.errors.append(ValidationIssue(label, None, "Entity entry must be an object."))
            continue
        name = str(ent.get("name") or "").strip()
        entity_type = str(ent.get("entity_type") or "").strip().upper()
        if not name:
            batch.errors.append(ValidationIssue(label, "name", "Missing entity name."))
            continue
        if entity_type not in VALID_ENTITY_TYPES:
            batch.errors.append(
                ValidationIssue(label, "entity_type", f"Unsupported entity_type {entity_type!r}.")
            )
            continue

        geom_json: dict[str, Any] | None = None
        c_lat: float | None = None
        c_lon: float | None = None
        try:
            if ent.get("geometry") is not None:
                gs = validate_and_summarise_geojson(ent["geometry"])
                geom_json = gs.geometry_geojson
                c_lat, c_lon = gs.centroid_lat, gs.centroid_lon
            elif ent.get("latitude") is not None and ent.get("longitude") is not None:
                geom_json = point_to_geojson(float(ent["latitude"]), float(ent["longitude"]))
                c_lon, c_lat = geom_json["coordinates"][0], geom_json["coordinates"][1]
        except (ValueError, GeospatialValidationError) as exc:
            batch.errors.append(ValidationIssue(label, "geometry", str(exc)))
            continue

        batch.entities.append(
            ParsedEntityCandidate(
                external_id=str(ent.get("id") or "").strip() or None,
                name=name,
                entity_type=entity_type,
                description=str(ent.get("description") or "").strip(),
                aliases=[str(a) for a in (ent.get("aliases") or [])],
                properties=dict(ent.get("properties") or {}),
                geometry_geojson=geom_json,
                centroid_lat=c_lat,
                centroid_lon=c_lon,
            )
        )

    seen_fp: set[str] = set()
    for idx, obs in enumerate(doc.get("observations") or []):
        label = f"observations[{idx}]"
        if not isinstance(obs, dict):
            batch.errors.append(ValidationIssue(label, None, "Observation entry must be an object."))
            continue
        entity_ref = str(obs.get("entity_ref") or obs.get("entity_id") or "").strip()
        if not entity_ref:
            batch.errors.append(ValidationIssue(label, "entity_ref", "Missing entity_ref."))
            continue
        try:
            obs_dt = normalise_timestamp_utc(obs.get("observed_at") or "")
            norm = normalise_observation_value(
                str(obs.get("observed_property") or ""),
                obs.get("observed_value"),
                obs.get("measurement_unit") or obs.get("unit"),
            )
            vf = (
                normalise_timestamp_utc(obs["valid_from"])
                if obs.get("valid_from")
                else obs_dt
            )
            vt = normalise_timestamp_utc(obs["valid_to"]) if obs.get("valid_to") else None
        except NormalisationError as exc:
            batch.errors.append(ValidationIssue(label, "normalisation", str(exc)))
            continue

        lat_val: float | None = None
        lon_val: float | None = None
        if obs.get("latitude") is not None or obs.get("longitude") is not None:
            try:
                pt = point_to_geojson(float(obs["latitude"]), float(obs["longitude"]))
                lon_val, lat_val = pt["coordinates"][0], pt["coordinates"][1]
            except (TypeError, ValueError, GeospatialValidationError) as exc:
                batch.errors.append(ValidationIssue(label, "coordinates", str(exc)))
                continue

        src_override = str(obs.get("source_id") or "").strip() or None
        fp = compute_observation_fingerprint(
            src_override or source_key,
            entity_ref,
            obs_dt.isoformat(),
            norm.observed_property,
            norm.observed_value,
        )
        if fp in seen_fp:
            batch.errors.append(
                ValidationIssue(label, "duplicate", "Duplicate observation skipped within JSON batch.")
            )
            continue
        seen_fp.add(fp)

        batch.observations.append(
            ParsedObservationCandidate(
                external_id=str(obs.get("id") or "").strip() or None,
                entity_ref=entity_ref,
                entity_type_hint=str(obs.get("entity_type") or "").strip().upper() or None,
                latitude=lat_val,
                longitude=lon_val,
                source_id_override=src_override,
                observed_at=obs_dt,
                normalised=norm,
                quality_notes=str(obs.get("quality_notes") or "").strip() or None,
                create_claim=bool(obs.get("create_claim", True)),
                valid_from=vf,
                valid_to=vt,
                fingerprint=fp,
            )
        )

    return batch
