"""Application entry point. Run locally with:  uvicorn app.main:app --reload"""

import logging

from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.assistant.router import router as assistant_router
from app.core.config import Settings, get_settings
from app.core.errors import register_error_handlers
from app.core.health import router as health_router
from app.cricket.router import router as cricket_router
from app.football.router import router as football_router
from app.shared.router import router as sources_router

API_PREFIX = "/api/v1"


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    logging.basicConfig(level=settings.log_level)

    app = FastAPI(
        title="MatchIQ API",
        version="0.1.0",
        # Interactive docs are handy in development but not exposed in production.
        docs_url=None if settings.is_production else "/docs",
        redoc_url=None,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
    )
    register_error_handlers(app)

    api = APIRouter(prefix=API_PREFIX)
    api.include_router(health_router)
    api.include_router(sources_router)
    api.include_router(cricket_router)
    api.include_router(football_router)
    api.include_router(assistant_router)
    app.include_router(api)
    return app


app = create_app()
