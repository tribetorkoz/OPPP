"""DEE FastAPI Application - Production Ready"""

import uuid
from contextlib import asynccontextmanager
from typing import AsyncGenerator

import structlog
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.gzip import GZipMiddleware

from dee.config import get_settings
from dee.database import create_tables
from dee.exceptions import DEEException
from dee.logging_ import configure_logging, get_logger
from dee.middleware import RateLimitMiddleware

# Configure logging
configure_logging()
logger = get_logger(__name__)

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Application lifespan handler."""
    logger.info(
        "Starting DEE API",
        version=settings.app_version,
        environment=settings.environment,
    )
    
    # Create tables on startup
    try:
        await create_tables()
        logger.info("Database tables created/verified")
    except Exception as e:
        logger.error("Database initialization failed", error=str(e))
    
    yield
    
    logger.info("Shutting down DEE API")


def create_app() -> FastAPI:
    """Create and configure FastAPI application."""
    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description="AI Data Infrastructure - Transform chaos into intelligence",
        docs_url="/docs" if settings.environment != "production" else None,
        redoc_url="/redoc" if settings.environment != "production" else None,
        openapi_url="/openapi.json" if settings.environment != "production" else None,
        lifespan=lifespan,
    )

    # Security middleware
    app.add_middleware(
        RateLimitMiddleware,
        requests_per_minute=settings.rate_limit_per_minute,
    )
    
    # CORS
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"] if settings.debug else ["https://dee.example.com"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    
    # Gzip compression
    app.add_middleware(GZipMiddleware, minimum_size=1000)

    # Request ID middleware
    @app.middleware("http")
    async def add_request_id(request: Request, call_next):
        request_id = request.headers.get("X-Request-ID", str(uuid.uuid4()))
        request.state.request_id = request_id
        
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        return response

    # Exception handlers
    @app.exception_handler(DEEException)
    async def dee_exception_handler(request: Request, exc: DEEException):
        logger.warning(
            "DEE exception",
            error=exc.message,
            code=exc.code,
            path=request.url.path,
        )
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": exc.message,
                "code": exc.code,
                "request_id": getattr(request.state, "request_id", None),
            },
        )

    @app.exception_handler(Exception)
    async def general_exception_handler(request: Request, exc: Exception):
        logger.error(
            "Unhandled exception",
            error=str(exc),
            path=request.url.path,
            exc_info=True,
        )
        return JSONResponse(
            status_code=500,
            content={
                "error": "Internal server error",
                "code": "internal_error",
                "request_id": getattr(request.state, "request_id", None),
            },
        )

    # Health check with detailed status
    @app.get("/health")
    async def health_check():
        return {
            "status": "healthy",
            "version": settings.app_version,
            "environment": settings.environment,
        }

    @app.get("/health/ready")
    async def readiness_check():
        """Detailed health check for Kubernetes."""
        checks = {
            "database": "unknown",
            "qdrant": "unknown",
            "redis": "unknown",
        }
        
        # Check database
        try:
            from dee.database import engine
            async with engine.connect() as conn:
                await conn.execute("SELECT 1")
            checks["database"] = "healthy"
        except Exception as e:
            checks["database"] = f"unhealthy: {str(e)}"
        
        # Check Qdrant
        try:
            from qdrant_client import QdrantClient
            client = QdrantClient(url=settings.qdrant_url)
            client.health()
            checks["qdrant"] = "healthy"
        except Exception:
            checks["qdrant"] = "unhealthy"
        
        # Check Redis
        try:
            import redis
            r = redis.from_url(settings.redis_url)
            r.ping()
            checks["redis"] = "healthy"
        except Exception:
            checks["redis"] = "unhealthy"
        
        all_healthy = all(v == "healthy" for v in checks.values())
        
        return JSONResponse(
            status_code=200 if all_healthy else 503,
            content={
                "status": "ready" if all_healthy else "not_ready",
                "checks": checks,
            },
        )

    # Include routers
    from dee.api.v1.routes import (
        ingest,
        query,
        connectors,
        graph,
        sync,
        admin,
        auth,
    )

    app.include_router(auth.router, prefix="/v1/auth", tags=["Authentication"])
    app.include_router(ingest.router, prefix="/v1/ingest", tags=["Ingestion"])
    app.include_router(query.router, prefix="/v1/query", tags=["Query"])
    app.include_router(connectors.router, prefix="/v1/connectors", tags=["Connectors"])
    app.include_router(graph.router, prefix="/v1/graph", tags=["Graph"])
    app.include_router(sync.router, prefix="/v1/sync", tags=["Sync"])
    app.include_router(admin.router, prefix="/v1/admin", tags=["Admin"])

    return app


app = create_app()
