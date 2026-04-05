"""FastAPI application entry point."""

import logging
from contextlib import asynccontextmanager
from typing import AsyncGenerator

import uvicorn
from fastapi import FastAPI
from fastapi.responses import JSONResponse

from api.config import get_settings
from api.routers.planning import router as planning_router
from api.routers.tasks import router as tasks_router

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Manage application startup and shutdown lifecycle.

    Args:
        app: The FastAPI application instance.

    Yields:
        None after setup completes.
    """
    settings = get_settings()
    logger.info("AITicketCreator starting up (db=%s).", settings.database_url.split("@")[-1])
    yield
    logger.info("Application shutting down.")


def create_app() -> FastAPI:
    """Create and configure the FastAPI application.

    Returns:
        Configured FastAPI application instance with routers registered.
    """
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description="AI-powered multi-agent pipeline for converting project briefs into tickets.",
        lifespan=lifespan,
    )

    # Include routers
    app.include_router(planning_router)
    app.include_router(tasks_router)

    @app.get("/health", tags=["health"])
    async def health() -> JSONResponse:
        """Health check endpoint for the FastAPI service.

        Returns:
            JSON response with service status.
        """
        return JSONResponse({"status": "ok", "service": settings.app_name})

    return app


app = create_app()


if __name__ == "__main__":
    settings = get_settings()
    uvicorn.run(
        "api.main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.debug,
    )
