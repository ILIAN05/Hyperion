#!/usr/bin/env python3
"""Deterministic CLI utility to initialise or reset the synthetic IFE SQLite database."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from backend.app.core.config import get_settings
from backend.app.core.database import configure_database, get_session_factory
from backend.app.data_fusion.pipeline import seed_synthetic_demonstration


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Initialise and seed the SOVEREIGN INTELLIGENCE synthetic flood database."
    )
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Drop existing tables and deterministically reload the synthetic dataset.",
    )
    parser.add_argument(
        "--database-url",
        default=None,
        help="Optional SQLAlchemy database URL override (defaults to IFE_DATABASE_URL).",
    )
    args = parser.parse_args()

    settings = get_settings()
    db_url = args.database_url or settings.database_url
    configure_database(db_url)

    session = get_session_factory()()
    try:
        summary = seed_synthetic_demonstration(session, reset_first=args.reset)
    finally:
        session.close()

    print(
        json.dumps(
            {
                "database_url": db_url,
                "reset_performed": args.reset,
                "seed_summary": summary,
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
