"""FastAPI application entry point for SOVEREIGN INTELLIGENCE — Prototype 001."""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend.app.api.router import api_router
from backend.app.core.config import get_settings
from backend.app.core.database import get_session_factory, init_db
from backend.app.data_fusion.pipeline import seed_synthetic_demonstration

logger = logging.getLogger("sovereign_ife")


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Initialise database tables and auto-seed synthetic demonstration if empty."""
    settings = get_settings()
    init_db()
    if settings.synthetic_mode:
        session = get_session_factory()()
        try:
            seed_synthetic_demonstration(session, reset_first=False)
        finally:
            session.close()
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=f"{settings.app_name} — {settings.app_subtitle}",
        description=(
            "Experimental civilian Intelligence Fusion Engine (Prototype 001 / v0.0.1). "
            "Operates strictly on synthetic, non-personal demonstration data."
        ),
        version=settings.app_version,
        lifespan=lifespan,
        docs_url="/api/docs",
        redoc_url="/api/redoc",
        openapi_url="/api/openapi.json",
    )

    # Restrictive local-first development CORS policy (Section 15)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Content-Type", "Accept"],
    )

    @app.exception_handler(Exception)
    async def _unhandled_exception_handler(
        _request: Request, exc: Exception
    ) -> JSONResponse:
        logger.exception("Unhandled error in IFE API: %s", exc)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={
                "detail": "Internal processing error. Implementation details are suppressed; consult local server logs."
            },
        )

    app.include_router(api_router)
    return app


app = create_app()
