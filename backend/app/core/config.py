"""Environment-driven settings for the Intelligence Fusion Engine."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_DB_PATH = REPO_ROOT / "backend" / "data_runtime" / "sovereign_ife.db"
SYNTHETIC_DATA_DIR = REPO_ROOT / "data" / "synthetic"


def _parse_bool(value: str | None, default: bool) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _parse_origins(raw: str | None) -> list[str]:
    if not raw:
        return [
            "http://127.0.0.1:5173",
            "http://localhost:5173",
            "http://127.0.0.1:4173",
            "http://localhost:4173",
        ]
    return [origin.strip() for origin in raw.split(",") if origin.strip()]


def _parse_iso_utc(raw: str | None, default_iso: str) -> datetime:
    target = (raw or default_iso).strip()
    if target.endswith("Z"):
        target = target[:-1] + "+00:00"
    dt = datetime.fromisoformat(target)
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


@dataclass(frozen=True)
class Settings:
    """Immutable runtime settings loaded from environment variables."""

    app_name: str = field(
        default_factory=lambda: os.getenv("IFE_APP_NAME", "SOVEREIGN INTELLIGENCE")
    )
    app_subtitle: str = "Intelligence Fusion Engine — Prototype 001"
    app_version: str = field(default_factory=lambda: os.getenv("IFE_APP_VERSION", "0.0.1"))
    environment: str = field(default_factory=lambda: os.getenv("IFE_ENV", "development"))
    synthetic_mode: bool = field(
        default_factory=lambda: _parse_bool(os.getenv("IFE_SYNTHETIC_MODE"), True)
    )
    host: str = field(default_factory=lambda: os.getenv("IFE_HOST", "127.0.0.1"))
    port: int = field(default_factory=lambda: int(os.getenv("IFE_PORT", "8000")))
    allowed_origins: list[str] = field(
        default_factory=lambda: _parse_origins(os.getenv("IFE_ALLOWED_ORIGINS"))
    )
    database_url: str = field(
        default_factory=lambda: os.getenv(
            "IFE_DATABASE_URL", f"sqlite:///{DEFAULT_DB_PATH.as_posix()}"
        )
    )
    max_import_bytes: int = field(
        default_factory=lambda: int(os.getenv("IFE_MAX_IMPORT_BYTES", str(5 * 1024 * 1024)))
    )
    default_freshness_hours: float = field(
        default_factory=lambda: float(os.getenv("IFE_DEFAULT_FRESHNESS_HOURS", "6.0"))
    )
    reference_time_utc: datetime = field(
        default_factory=lambda: _parse_iso_utc(
            os.getenv("IFE_REFERENCE_TIME_UTC"), "2026-11-14T12:00:00Z"
        )
    )
    synthetic_data_dir: Path = SYNTHETIC_DATA_DIR


def get_settings() -> Settings:
    """Return active configuration snapshot."""
    return Settings()
