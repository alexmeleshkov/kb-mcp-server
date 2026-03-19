"""
Main FastAPI application entry point.
"""

import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from .api import routes
from .api import auth_routes
from .api import conversation_routes
from .api import admin_routes
from .core.config import get_settings
from .core.logging import setup_logging
from .services.database import DatabaseService
from .services.database_pg import PostgresDatabaseService
from .services.database_azure import AzureSQLDatabaseService
from .services.llm import LLMService
from .services.chat import ChatService

# Optional: RDS app data services
try:
    import psycopg2
    from psycopg2 import pool
    PSYCOPG2_AVAILABLE = True
except ImportError:
    PSYCOPG2_AVAILABLE = False


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Application lifespan handler.
    Initialize services once at startup.
    """
    logger = setup_logging()
    settings = get_settings()

    logger.info(f"Starting {settings.app_name} v{settings.app_version}")

    # Initialize RDS connection pool for app data (auth, conversations, learning)
    app_db_pool = None
    if PSYCOPG2_AVAILABLE and settings.postgres_host:
        try:
            app_db_pool = pool.ThreadedConnectionPool(
                minconn=1,
                maxconn=5,
                host=settings.postgres_host,
                port=settings.postgres_port,
                user=settings.postgres_user,
                password=settings.postgres_password,
                database=settings.postgres_database
            )
            logger.info(f"RDS connection pool initialized: {settings.postgres_host}")

            # Initialize app data services
            from .services.app_data import init_app_data_service
            from .services.auth import init_auth_service

            init_app_data_service(app_db_pool)
            init_auth_service(app_db_pool)
            logger.info("App data and auth services initialized")
        except Exception as e:
            logger.warning(f"RDS connection failed: {e} - auth/conversations disabled")
            app_db_pool = None
    else:
        logger.info("RDS not configured - auth/conversations using local storage")

    # Initialize database service based on mode (for querying business data)
    logger.info(f"Initializing database service (mode: {settings.db_mode})...")
    if settings.db_mode == "azure":
        db_service = AzureSQLDatabaseService()
    elif settings.db_mode == "postgres":
        db_service = PostgresDatabaseService()
    else:
        db_service = DatabaseService()

    if db_service.test_connection():
        logger.info("Database connection successful")
        # Schema will be loaded lazily on first request to avoid slow S3 queries at startup
        logger.info(f"Schema will be loaded lazily (found {len(db_service._loaded_tables)} tables)")
    else:
        logger.warning("Database connection failed")

    logger.info("Initializing LLM service...")
    llm_service = LLMService()

    logger.info("Initializing chat service...")
    chat_service = ChatService(db_service, llm_service)

    # Store services in app state for access in routes
    app.state.db_service = db_service
    app.state.llm_service = llm_service
    app.state.chat_service = chat_service
    app.state.app_db_pool = app_db_pool

    logger.info("All services initialized")

    yield

    # Shutdown
    logger.info("Shutting down application")
    if app_db_pool:
        app_db_pool.closeall()
        logger.info("RDS connection pool closed")


def create_app() -> FastAPI:
    """
    Create and configure the FastAPI application.
    """
    settings = get_settings()

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description="Natural language interface for querying databases",
        docs_url="/api/docs",
        redoc_url="/api/redoc",
        openapi_url="/api/openapi.json",
        lifespan=lifespan
    )

    # Configure CORS
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Include API routes
    app.include_router(routes.router, prefix=settings.api_prefix)
    app.include_router(auth_routes.router, prefix=settings.api_prefix)
    app.include_router(conversation_routes.router, prefix=settings.api_prefix)
    app.include_router(admin_routes.router, prefix=settings.api_prefix)

    # Serve frontend static files in production
    static_dir = Path(__file__).parent.parent / "static"
    if static_dir.exists():
        app.mount("/assets", StaticFiles(directory=static_dir / "assets"), name="assets")

        @app.get("/{full_path:path}")
        async def serve_spa(full_path: str):
            """Serve the SPA for all non-API routes."""
            # Don't intercept API routes
            if full_path.startswith("api/"):
                return {"error": "Not found"}

            index_file = static_dir / "index.html"
            if index_file.exists():
                return FileResponse(index_file)
            return {"error": "Frontend not built"}

    return app


# Create application instance
app = create_app()
