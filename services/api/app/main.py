"""Stage Coach API - Main FastAPI application."""

from fastapi import FastAPI
from datetime import datetime
import os
import redis
from sqlalchemy import text

from app.rate_limit import TokenBucketMiddleware
from app.observability import (
    MetricsMiddleware,
    error_tracking_status,
    init_api_otel,
    otel_export_configured,
    render_metrics,
)
from app.splunk_logs import hec_configured, init_splunk_logs
from app.routers import (
    users,
    sessions,
    progress,
    evidence,
    exports,
    transparency,
    admin,
    plans,
    clarify,
    trends,
    goals,
    identity,
    practice,
    layout,
    chunk_uploads,
    screens,
)
from app.database import engine
from app.apple_oidc import refuse_static_jwks_in_production

init_api_otel()
init_splunk_logs(component="api")
refuse_static_jwks_in_production()

app = FastAPI(
    title="Stage Coach API",
    description="Evidence-based presentation coaching platform",
    version="0.2.0",
)

app.add_middleware(TokenBucketMiddleware)
app.add_middleware(MetricsMiddleware)

# Include routers
app.include_router(users.router, prefix="/api/v1", tags=["users"])
app.include_router(sessions.router, prefix="/api/v1", tags=["sessions"])
app.include_router(chunk_uploads.router, prefix="/api/v1", tags=["sessions"])
app.include_router(layout.router, prefix="/api/v1", tags=["layout"])
app.include_router(screens.router, prefix="/api/v1", tags=["screens"])
app.include_router(progress.router, prefix="/api/v1", tags=["progress"])
app.include_router(evidence.router, prefix="/api/v1", tags=["evidence"])
app.include_router(exports.router, prefix="/api/v1", tags=["exports"])
app.include_router(transparency.router, prefix="/api/v1", tags=["transparency"])
app.include_router(admin.router, prefix="/api/v1", tags=["admin"])
app.include_router(plans.router, prefix="/api/v1", tags=["plans"])
app.include_router(clarify.router, prefix="/api/v1", tags=["plans"])
app.include_router(trends.router, prefix="/api/v1", tags=["trends"])
app.include_router(goals.router, prefix="/api/v1", tags=["goals"])
app.include_router(identity.router, prefix="/api/v1", tags=["auth"])
app.include_router(practice.router, prefix="/api/v1", tags=["practice"])


@app.get("/")
async def root():
    """Root endpoint."""
    return {
        "name": "Stage Coach API",
        "version": "0.2.0",
        "phase": "mvp",
    }


@app.get("/metrics")
async def metrics():
    """Prometheus scrape. Labels are handler templates only (no PII)."""
    from fastapi.responses import Response

    body, content_type = render_metrics()
    return Response(content=body, media_type=content_type)


@app.get("/observability")
async def observability():
    return {
        "traces": otel_export_configured(),
        "metrics": "/metrics",
        "logs": hec_configured(),
        "error_tracking": error_tracking_status(),
    }


@app.get("/health")
async def health():
    """Health check endpoint.
    
    Returns:
        Status and timestamp
    """
    return {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
    }


@app.get("/ready")
async def ready():
    """Readiness verifies dependencies without exposing connection details."""
    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))
    redis.from_url(os.getenv("REDIS_URL", "redis://localhost:6379")).ping()
    return {"status": "ready", "version": app.version}
