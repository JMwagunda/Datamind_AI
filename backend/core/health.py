"""
Health Check System
───────────────────
Comprehensive health checks for all downstream dependencies.
Used by:
  • GET /api/admin/health   — full details (admin only)
  • GET /healthz            — liveness probe (no auth, k8s/Docker)
  • GET /readyz             — readiness probe (no auth, k8s/Docker)

Checks: PostgreSQL, MinIO, Ollama
Each check has a 5s timeout and returns ok / degraded / down + latency.
"""

from __future__ import annotations
import asyncio
import logging
import time
from typing import Literal

logger = logging.getLogger(__name__)

ServiceStatus = Literal["ok", "degraded", "down"]


async def check_postgres() -> dict:
    """Ping the database with a lightweight SELECT 1."""
    start = time.perf_counter()
    try:
        from core.database import AsyncSessionLocal
        from sqlalchemy import text
        async with AsyncSessionLocal() as db:
            await db.execute(text("SELECT 1"))
        latency_ms = round((time.perf_counter() - start) * 1000, 1)
        return {"name": "postgres", "status": "ok", "latency_ms": latency_ms}
    except Exception as e:
        logger.error(f"Postgres health check failed: {e}")
        return {"name": "postgres", "status": "down", "detail": str(e)[:120]}


async def check_minio() -> dict:
    """List buckets to verify MinIO connectivity."""
    start = time.perf_counter()
    try:
        from core.storage import storage
        loop = asyncio.get_event_loop()
        buckets = await loop.run_in_executor(None, storage.client.list_buckets)
        latency_ms = round((time.perf_counter() - start) * 1000, 1)
        return {"name": "minio", "status": "ok", "latency_ms": latency_ms, "buckets": len(buckets)}
    except Exception as e:
        logger.error(f"MinIO health check failed: {e}")
        return {"name": "minio", "status": "down", "detail": str(e)[:120]}


async def check_ollama() -> dict:
    """Call Ollama /api/tags to verify the model server is up."""
    start = time.perf_counter()
    try:
        import ollama
        from core.config import settings
        client = ollama.AsyncClient(host=settings.ollama_host)
        models = await client.list()
        model_names = [m.model for m in (models.models or [])]
        latency_ms = round((time.perf_counter() - start) * 1000, 1)
        has_main  = any(settings.ollama_model_main in m for m in model_names)
        has_code  = any(settings.ollama_model_code in m for m in model_names)
        status: ServiceStatus = "ok" if (has_main and has_code) else "degraded"
        return {
            "name":       "ollama",
            "status":     status,
            "latency_ms": latency_ms,
            "models":     model_names,
            "detail":     None if status == "ok" else f"Missing models. Have: {model_names}",
        }
    except Exception as e:
        logger.error(f"Ollama health check failed: {e}")
        return {"name": "ollama", "status": "down", "detail": str(e)[:120]}


async def full_health_check() -> dict:
    """
    Run all checks concurrently with a 5s timeout each.
    Returns a summary dict suitable for the /admin/health endpoint.
    """
    from core.config import settings

    checks = await asyncio.gather(
        asyncio.wait_for(check_postgres(), timeout=5.0),
        asyncio.wait_for(check_minio(),   timeout=5.0),
        asyncio.wait_for(check_ollama(),  timeout=5.0),
        return_exceptions=True,
    )

    services = []
    for result in checks:
        if isinstance(result, Exception):
            services.append({"name": "unknown", "status": "down", "detail": str(result)})
        else:
            services.append(result)

    overall = "ok"
    if any(s["status"] == "down" for s in services):
        overall = "down"
    elif any(s["status"] == "degraded" for s in services):
        overall = "degraded"

    return {
        "status":      overall,
        "version":     "3.0.0",
        "environment": settings.environment,
        "services":    services,
    }


async def liveness() -> dict:
    """
    Liveness probe — just confirms the process is alive.
    Fast: no external calls. Used by k8s livenessProbe.
    """
    return {"status": "ok", "check": "liveness"}


async def readiness() -> dict:
    """
    Readiness probe — confirms the service can accept traffic.
    Checks DB only (the most critical dependency).
    Used by k8s readinessProbe.
    """
    db = await asyncio.wait_for(check_postgres(), timeout=3.0)
    status = "ok" if db["status"] == "ok" else "not_ready"
    return {"status": status, "postgres": db["status"]}
