"""
app.py — FastAPI application factory for the ClawTower Fetcher API.

The fetcher is the read-side observability component.  It retrieves workflow
and session data from storage so monitoring tools, dashboards, and APIs can
expose system activity in a useful way.
"""

from __future__ import annotations

from fastapi import FastAPI

from .models import HealthResponse
from .routes import sessions, workflows, states, skills, cross_link


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    application = FastAPI(
        title="ClawTower Fetcher API",
        description=(
            "Read-side observability API for ClawTower. "
            "Provides timeline views, state summaries, and cross-links "
            "between workflow runs and agent sessions."
        ),
        version="0.1.0",
    )

    # Health check
    @application.get(
        "/health",
        tags=["health"],
        response_model=HealthResponse,
        summary="Liveness check",
        description="Returns `{\"status\": \"ok\"}` when the service is running.",
    )
    async def health() -> HealthResponse:
        """Liveness check — returns ok when the service is running."""
        return HealthResponse(status="ok")

    # Mount routers
    application.include_router(sessions.router, prefix="/sessions", tags=["sessions"])
    application.include_router(workflows.router, prefix="/workflows", tags=["workflows"])
    application.include_router(states.router, prefix="/states", tags=["states"])
    application.include_router(skills.router, prefix="/skills", tags=["skills"])
    application.include_router(cross_link.router, prefix="/cross-link", tags=["cross-link"])

    return application


# Module-level app instance for uvicorn
app = create_app()
