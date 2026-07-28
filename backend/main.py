"""
DataMind AI — FastAPI Application Entry Point
Phase 4: Production-hardened with structured logging, metrics, rate limiting.
"""

from __future__ import annotations
import logging
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from core.config import settings
from core.database import create_tables
from core.logging_config import setup_logging, RequestIDMiddleware
from core.metrics import PrometheusMiddleware, metrics_endpoint

logger = logging.getLogger(__name__)


# ── Lifespan ──────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    # ── Startup ──
    json_logs = settings.environment != "development"
    setup_logging(
        level=settings.log_level,
        environment=settings.environment,
        json_logs=json_logs,
    )
    logger.info("DataMind AI starting", extra={"environment": settings.environment, "version": "3.0.0"})

    await create_tables()

    # Seed admin user on first boot
    await _ensure_admin_user()

    logger.info("DataMind AI ready", extra={"host": "0.0.0.0", "port": 8000})
    yield

    # ── Shutdown ──
    logger.info("DataMind AI shutting down")


# ── App factory ───────────────────────────────────────────────────

app = FastAPI(
    title="DataMind AI",
    description="Local AI-powered data analyst platform",
    version="3.0.0",
    docs_url="/docs" if settings.environment != "production" else None,
    redoc_url=None,
    lifespan=lifespan,
)

# ── Middleware (order matters — outermost = first to receive request) ──

# 1. Request ID injection (before everything so all logs carry it)
app.add_middleware(RequestIDMiddleware)

# 2. Prometheus metrics
app.add_middleware(PrometheusMiddleware)

# 3. CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Routes ────────────────────────────────────────────────────────

from api.routes import auth, datasets, analysis, reports, admin

app.include_router(auth.router,     prefix="/api")
app.include_router(datasets.router, prefix="/api")
app.include_router(analysis.router, prefix="/api")
app.include_router(reports.router,  prefix="/api")
app.include_router(admin.router,    prefix="/api")

# Prometheus scrape endpoint (no auth — scraped internally by Prometheus only)
app.add_route("/metrics", metrics_endpoint)

# k8s / Docker health probes (no auth)
@app.get("/healthz", tags=["Health"], include_in_schema=False)
async def liveness_probe():
    from core.health import liveness
    return await liveness()

@app.get("/readyz", tags=["Health"], include_in_schema=False)
async def readiness_probe():
    from core.health import readiness
    result = await readiness()
    status_code = 200 if result["status"] == "ok" else 503
    return JSONResponse(content=result, status_code=status_code)


# ── Global exception handler ──────────────────────────────────────

@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    logger.error(
        "Unhandled exception",
        exc_info=exc,
        extra={"path": request.url.path, "method": request.method},
    )
    return JSONResponse(
        status_code=500,
        content={"detail": "An internal error occurred. Please try again."},
    )


# ── Admin user seed ───────────────────────────────────────────────

async def _ensure_admin_user():
    """Create default admin account on first boot if it doesn't exist."""
    from core.database import AsyncSessionLocal
    from core.security import hash_password
    from models.user import User, UserRole
    from sqlalchemy import select

    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(User).where(User.email == settings.initial_admin_email)
        )
        if result.scalar_one_or_none():
            return

        admin = User(
            email=settings.initial_admin_email,
            full_name=settings.initial_admin_full_name,
            hashed_password=hash_password(settings.initial_admin_password),
            role=UserRole.ADMIN,
        )
        db.add(admin)
        await db.commit()
        logger.warning(
            "Default admin account created — CHANGE THE PASSWORD IMMEDIATELY",
            extra={"email": settings.initial_admin_email},
        )


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000, reload=False)
