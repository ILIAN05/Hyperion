"""SQLAlchemy 2.0 database engine and session lifecycle management.

Designed for zero-configuration local SQLite operation while preserving clean
compatibility with PostgreSQL / PostGIS via `IFE_DATABASE_URL`.
"""

from __future__ import annotations

from collections.abc import Generator
from pathlib import Path
from typing import Any

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from backend.app.core.config import get_settings


class Base(DeclarativeBase):
    """Declarative base class for all IFE persistence models."""


def _ensure_sqlite_parent_dir(database_url: str) -> None:
    if database_url.startswith("sqlite:///") and ":memory:" not in database_url:
        raw_path = database_url.replace("sqlite:///", "", 1)
        db_path = Path(raw_path)
        db_path.parent.mkdir(parents=True, exist_ok=True)


def build_engine(database_url: str | None = None) -> Engine:
    """Create a SQLAlchemy 2.0 Engine with SQLite foreign-key enforcement when applicable."""
    url = database_url or get_settings().database_url
    _ensure_sqlite_parent_dir(url)

    connect_args: dict[str, Any] = {}
    if url.startswith("sqlite"):
        connect_args["check_same_thread"] = False

    engine = create_engine(url, future=True, pool_pre_ping=True, connect_args=connect_args)

    if url.startswith("sqlite"):

        @event.listens_for(engine, "connect")
        def _set_sqlite_pragma(dbapi_connection: Any, _connection_record: Any) -> None:
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.close()

    return engine


_ENGINE: Engine | None = None
_SESSION_FACTORY: sessionmaker[Session] | None = None


def configure_database(database_url: str | None = None) -> Engine:
    """Initialise or reconfigure the active engine and session factory (useful in tests)."""
    global _ENGINE, _SESSION_FACTORY
    if _ENGINE is not None:
        _ENGINE.dispose()
    _ENGINE = build_engine(database_url)
    _SESSION_FACTORY = sessionmaker(
        bind=_ENGINE,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
        class_=Session,
    )
    return _ENGINE


def get_engine() -> Engine:
    if _ENGINE is None:
        return configure_database()
    return _ENGINE


def get_session_factory() -> sessionmaker[Session]:
    if _SESSION_FACTORY is None:
        configure_database()
    assert _SESSION_FACTORY is not None
    return _SESSION_FACTORY


def init_db() -> None:
    """Create all declared tables if they do not yet exist."""
    import backend.app.models.entities  # noqa: F401

    Base.metadata.create_all(bind=get_engine())


def reset_db() -> None:
    """Drop and recreate all tables deterministically (for synthetic demo reset & tests)."""
    import backend.app.models.entities  # noqa: F401

    engine = get_engine()
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a transactional SQLAlchemy Session."""
    session = get_session_factory()()
    try:
        yield session
    finally:
        session.close()
