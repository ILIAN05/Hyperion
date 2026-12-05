"""Pure deterministic normalisation functions for Layer B of the Intelligence Fusion Engine.

Preserves original raw values and units alongside canonical normalised representations.
Never silently coerces missing or unknown values to zero.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import UTC, datetime

UNKNOWN_SENTINELS = {
    "",
    "null",
    "none",
    "na",
    "n/a",
    "nan",
    "unknown",
    "missing",
    "unspecified",
    "?",
    "-",
}

PROPERTY_ALIASES: dict[str, str] = {
    "water_level": "water_level_m",
    "water_level_cm": "water_level_m",
    "water_level_m": "water_level_m",
    "stage_height": "water_level_m",
    "river_stage": "water_level_m",
    "precipitation": "precipitation_rate_mm_h",
    "rainfall": "precipitation_rate_mm_h",
    "precipitation_mm_h": "precipitation_rate_mm_h",
    "precipitation_rate_mm_h": "precipitation_rate_mm_h",
    "wind_speed": "wind_speed_m_s",
    "wind_speed_kmh": "wind_speed_m_s",
    "wind_speed_m_s": "wind_speed_m_s",
    "air_temperature": "temperature_c",
    "temperature": "temperature_c",
    "temperature_c": "temperature_c",
    "status": "operational_status",
    "bridge_status": "operational_status",
    "road_status": "operational_status",
    "operational_status": "operational_status",
    "clearance_status": "structural_clearance_status",
    "structural_clearance_status": "structural_clearance_status",
    "pump_capacity": "pump_status",
    "pump_status": "pump_status",
    "surface_load_limit": "load_limit_tonnes",
    "load_limit_tonnes": "load_limit_tonnes",
    "inundation_depth": "inundation_depth_m",
    "inundation_depth_cm": "inundation_depth_m",
    "inundation_depth_m": "inundation_depth_m",
}

STATUS_VALUE_ALIASES: dict[str, str] = {
    "open": "OPEN",
    "passable": "OPEN",
    "normal": "OPEN",
    "closed": "CLOSED",
    "impassable": "CLOSED",
    "shut": "CLOSED",
    "submerged": "SUBMERGED_CLOSED",
    "submerged_closed": "SUBMERGED_CLOSED",
    "restricted": "RESTRICTED_HEAVY_VEHICLES",
    "restricted_heavy_vehicles": "RESTRICTED_HEAVY_VEHICLES",
    "light_vehicles_only": "RESTRICTED_HEAVY_VEHICLES",
    "blocked_debris": "BLOCKED_DEBRIS",
    "active": "ACTIVE",
    "standby": "STANDBY",
    "degraded": "DEGRADED",
    "offline": "OFFLINE",
}


class NormalisationError(ValueError):
    """Raised when incoming timestamp or scalar syntax cannot be normalised."""


@dataclass(frozen=True)
class NormalisedObservationValue:
    observed_property: str
    raw_property: str
    observed_value: str
    numeric_value: float | None
    raw_value: str | None
    measurement_unit: str | None
    raw_unit: str | None
    is_unknown: bool


def canonicalise_slug(text: str) -> str:
    """Convert an entity or identifier label into a deterministic lowercase ASCII key."""
    lowered = text.strip().lower()
    lowered = (
        lowered.replace("ä", "a")
        .replace("á", "a")
        .replace("à", "a")
        .replace("ë", "e")
        .replace("é", "e")
        .replace("è", "e")
        .replace("ï", "i")
        .replace("ö", "o")
        .replace("ü", "u")
    )
    slug = re.sub(r"[^a-z0-9]+", "-", lowered).strip("-")
    if not slug:
        raise NormalisationError(f"Cannot derive canonical identifier from {text!r}.")
    return slug


def normalise_timestamp_utc(value: str | datetime) -> datetime:
    """Parse ISO-8601 strings or datetimes into timezone-aware UTC datetimes."""
    if isinstance(value, datetime):
        if value.tzinfo is None:
            return value.replace(tzinfo=UTC)
        return value.astimezone(UTC)

    if not isinstance(value, str) or not value.strip():
        raise NormalisationError("Timestamp is missing or empty.")

    cleaned = value.strip()
    if cleaned.endswith(("Z", "z")):
        cleaned = cleaned[:-1] + "+00:00"
    elif " " in cleaned and "T" not in cleaned:
        cleaned = cleaned.replace(" ", "T", 1)

    try:
        dt = datetime.fromisoformat(cleaned)
    except ValueError as exc:
        raise NormalisationError(f"Invalid ISO-8601 timestamp {value!r}: {exc}") from exc

    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def normalise_property_name(raw_property: str) -> str:
    if not raw_property or not raw_property.strip():
        raise NormalisationError("Observed property name cannot be empty.")
    key = re.sub(r"[^a-z0-9]+", "_", raw_property.strip().lower()).strip("_")
    return PROPERTY_ALIASES.get(key, key)


def normalise_observation_value(
    raw_property: str,
    raw_value: str | float | None,
    raw_unit: str | None = None,
) -> NormalisedObservationValue:
    """Normalise property, value, and measurement unit while preserving raw provenance."""
    canonical_prop = normalise_property_name(raw_property)
    raw_val_str = None if raw_value is None else str(raw_value)
    raw_unit_clean = raw_unit.strip() if isinstance(raw_unit, str) and raw_unit.strip() else None

    if raw_value is None or str(raw_value).strip().lower() in UNKNOWN_SENTINELS:
        return NormalisedObservationValue(
            observed_property=canonical_prop,
            raw_property=raw_property.strip(),
            observed_value="UNKNOWN",
            numeric_value=None,
            raw_value=raw_val_str,
            measurement_unit=None,
            raw_unit=raw_unit_clean,
            is_unknown=True,
        )

    val_str = str(raw_value).strip()
    unit_lower = (raw_unit_clean or "").lower()

    # Check if property expects categorical status normalisation
    if canonical_prop in {"operational_status", "structural_clearance_status", "pump_status"}:
        lookup = re.sub(r"[^a-z0-9]+", "_", val_str.lower()).strip("_")
        canonical_status = STATUS_VALUE_ALIASES.get(lookup, val_str.upper())
        return NormalisedObservationValue(
            observed_property=canonical_prop,
            raw_property=raw_property.strip(),
            observed_value=canonical_status,
            numeric_value=None,
            raw_value=raw_val_str,
            measurement_unit=None,
            raw_unit=raw_unit_clean,
            is_unknown=False,
        )

    # Attempt numeric parsing & physical unit conversion
    try:
        numeric = float(val_str)
    except ValueError:
        return NormalisedObservationValue(
            observed_property=canonical_prop,
            raw_property=raw_property.strip(),
            observed_value=val_str,
            numeric_value=None,
            raw_value=raw_val_str,
            measurement_unit=raw_unit_clean,
            raw_unit=raw_unit_clean,
            is_unknown=False,
        )

    norm_num = numeric
    norm_unit = raw_unit_clean

    # Length / depth conversions -> metres (m)
    if unit_lower in {"cm", "centimeter", "centimeters", "centimetre", "centimetres"} or (
        raw_property.strip().lower().endswith("_cm") and not unit_lower
    ):
        norm_num = round(numeric / 100.0, 4)
        norm_unit = "m"
    elif unit_lower in {"mm", "millimeter", "millimeters"} and canonical_prop in {
        "water_level_m",
        "inundation_depth_m",
    }:
        norm_num = round(numeric / 1000.0, 4)
        norm_unit = "m"
    elif unit_lower in {"m", "meter", "meters", "metre", "metres"} or canonical_prop in {
        "water_level_m",
        "inundation_depth_m",
    }:
        norm_num = round(numeric, 4)
        norm_unit = "m"
    # Speed conversions -> m/s
    elif unit_lower in {"km/h", "kmh", "kph"} or (
        raw_property.strip().lower().endswith("_kmh") and not unit_lower
    ):
        norm_num = round(numeric / 3.6, 3)
        norm_unit = "m/s"
    elif unit_lower in {"m/s", "mps"}:
        norm_num = round(numeric, 3)
        norm_unit = "m/s"
    # Precipitation rate -> mm/h
    elif unit_lower in {"mm/h", "mm/hr", "mmph"} or canonical_prop == "precipitation_rate_mm_h":
        norm_num = round(numeric, 2)
        norm_unit = "mm/h"
    # Temperature -> degC
    elif unit_lower in {"c", "°c", "degc", "celsius"} or canonical_prop == "temperature_c":
        norm_num = round(numeric, 2)
        norm_unit = "degC"
    elif unit_lower in {"f", "°f", "fahrenheit"}:
        norm_num = round((numeric - 32.0) * (5.0 / 9.0), 2)
        norm_unit = "degC"
    elif unit_lower in {"t", "ton", "tons", "tonne", "tonnes"} or canonical_prop == "load_limit_tonnes":
        norm_num = round(numeric, 2)
        norm_unit = "t"

    formatted_num = f"{norm_num:g}" if norm_unit not in {"m", "degC"} else f"{norm_num:.2f}"
    return NormalisedObservationValue(
        observed_property=canonical_prop,
        raw_property=raw_property.strip(),
        observed_value=formatted_num,
        numeric_value=norm_num,
        raw_value=raw_val_str,
        measurement_unit=norm_unit,
        raw_unit=raw_unit_clean,
        is_unknown=False,
    )
