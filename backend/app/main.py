"""
Invenio Backend — FastAPI Application

Entry Point: app/main.py

This module creates the FastAPI application instance and registers all routers.
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routers import research, correlation, workflow, workspace
from app.core.config import settings
from app.core.http_client import close_http_client


def create_application() -> FastAPI:
    """
    Application factory.

    Creates and configures the FastAPI instance with all middleware,
    routers, and lifecycle event handlers.

    Returns:
        FastAPI: Configured application instance.
    """
    application = FastAPI(
        title="Invenio API",
        description=(
            "Give Invenio a research topic. Five agents search other fields for the same problem, "
            "already solved, and suggest what new field could grow from it."
        ),
        version="0.1.0",
        docs_url="/api/docs",
        redoc_url="/api/redoc",
        openapi_url="/api/openapi.json",
    )

    # ── Middleware ─────────────────────────────────────
    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # ── Routers ────────────────────────────────────────
    application.include_router(research.router, prefix=settings.API_V1_PREFIX + "/research", tags=["Research"])
    application.include_router(correlation.router, prefix=settings.API_V1_PREFIX + "/correlation", tags=["Correlation Engine"])
    application.include_router(workflow.router, prefix=settings.API_V1_PREFIX + "/workflow", tags=["Workflow Engine"])
    application.include_router(workspace.router, prefix=settings.API_V1_PREFIX + "/workspace", tags=["Workspace & Reports"])

    # ── Lifecycle Events ───────────────────────────────
    @application.on_event("shutdown")
    async def shutdown_event() -> None:
        """
        Application shutdown handler.
        Closes the shared HTTP client.
        """
        await close_http_client()

    # ── Health Check ───────────────────────────────────
    @application.get("/health", tags=["System"])
    async def health_check() -> dict:
        """
        Health check endpoint.
        Returns application status and version.
        """
        return {
            "status": "healthy",
            "version": "0.1.0",
        }

    return application


# Application instance — used by uvicorn
app = create_application()
