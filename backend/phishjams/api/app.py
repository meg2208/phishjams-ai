"""FastAPI application factory."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from phishjams.api.routes import ask, health, search, shows
from phishjams.config import settings


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    app = FastAPI(
        title="Phish Jams AI",
        description="The smartest Phish companion — AI-powered search and Q&A.",
        version="0.1.0",
    )

    # CORS — Security review blocker fix
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins.split(","),
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Routes
    app.include_router(health.router, prefix="/api")
    app.include_router(search.router, prefix="/api")
    app.include_router(ask.router, prefix="/api")
    app.include_router(shows.router, prefix="/api")

    return app


app = create_app()
