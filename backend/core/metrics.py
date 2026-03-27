"""
Prometheus Metrics
──────────────────
Exposes application-level metrics at GET /metrics using prometheus_client.

Metrics collected:
  • http_requests_total          — request count by method/route/status
  • http_request_duration_seconds — latency histogram by route
  • analysis_jobs_total           — job completions by status (success/failed)
  • analysis_duration_seconds     — end-to-end pipeline duration histogram
  • active_websockets             — gauge of live WS connections
  • datasets_uploaded_total       — uploads by file extension
  • ollama_request_duration_seconds — LLM call latency
  • db_pool_size / db_pool_checked_out — connection pool health

The FastAPI middleware intercepts every request; individual routes
call the counter/histogram helpers directly for domain events.
"""

from __future__ import annotations
import time
import logging
from functools import wraps
from typing import Callable

from prometheus_client import (
    Counter,
    Histogram,
    Gauge,
    CollectorRegistry,
    generate_latest,
    CONTENT_TYPE_LATEST,
)
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

logger = logging.getLogger(__name__)

# ── Registry ──────────────────────────────────────────────────────
# Use default registry; isolate in tests with custom registries.
registry = CollectorRegistry(auto_describe=False)

# ── HTTP metrics ──────────────────────────────────────────────────
HTTP_REQUESTS = Counter(
    "datamind_http_requests_total",
    "Total HTTP requests",
    ["method", "route", "status_code"],
    registry=registry,
)

HTTP_DURATION = Histogram(
    "datamind_http_request_duration_seconds",
    "HTTP request latency",
    ["method", "route"],
    buckets=[0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0],
    registry=registry,
)

# ── Analysis job metrics ──────────────────────────────────────────
ANALYSIS_JOBS = Counter(
    "datamind_analysis_jobs_total",
    "Analysis jobs completed",
    ["status"],   # success | failed
    registry=registry,
)

ANALYSIS_DURATION = Histogram(
    "datamind_analysis_duration_seconds",
    "End-to-end analysis pipeline duration",
    buckets=[30, 60, 90, 120, 180, 300, 600],
    registry=registry,
)

ACTIVE_WEBSOCKETS = Gauge(
    "datamind_active_websockets",
    "Currently open WebSocket connections",
    registry=registry,
)

# ── Dataset metrics ───────────────────────────────────────────────
DATASETS_UPLOADED = Counter(
    "datamind_datasets_uploaded_total",
    "Datasets uploaded",
    ["extension"],
    registry=registry,
)

DATASET_SIZE = Histogram(
    "datamind_dataset_size_bytes",
    "Dataset file sizes",
    buckets=[1e4, 1e5, 1e6, 10e6, 50e6, 100e6, 500e6],
    registry=registry,
)

# ── LLM metrics ───────────────────────────────────────────────────
OLLAMA_REQUESTS = Counter(
    "datamind_ollama_requests_total",
    "Ollama API requests",
    ["model", "status"],
    registry=registry,
)

OLLAMA_DURATION = Histogram(
    "datamind_ollama_request_duration_seconds",
    "Ollama API call latency",
    ["model"],
    buckets=[1, 5, 10, 20, 30, 60, 120],
    registry=registry,
)

# ── DB metrics ────────────────────────────────────────────────────
DB_POOL_SIZE = Gauge(
    "datamind_db_pool_size",
    "Database connection pool size",
    registry=registry,
)

DB_POOL_CHECKED_OUT = Gauge(
    "datamind_db_pool_checked_out",
    "Database connections currently checked out",
    registry=registry,
)

# ── Auth metrics ──────────────────────────────────────────────────
AUTH_ATTEMPTS = Counter(
    "datamind_auth_attempts_total",
    "Authentication attempts",
    ["outcome"],  # success | failure
    registry=registry,
)


# ── ASGI middleware ───────────────────────────────────────────────

class PrometheusMiddleware(BaseHTTPMiddleware):
    """
    Intercepts every request and records HTTP metrics.
    Route labels are normalized so /datasets/abc123 → /datasets/{id}
    """

    # Routes to skip (avoid high-cardinality /metrics polluting itself)
    SKIP_PATHS = frozenset({"/metrics", "/health", "/favicon.ico"})

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        path = request.url.path

        if path in self.SKIP_PATHS:
            return await call_next(request)

        route = self._normalize_path(path)
        method = request.method

        start = time.perf_counter()
        response = await call_next(request)
        duration = time.perf_counter() - start

        status = str(response.status_code)
        HTTP_REQUESTS.labels(method=method, route=route, status_code=status).inc()
        HTTP_DURATION.labels(method=method, route=route).observe(duration)

        return response

    @staticmethod
    def _normalize_path(path: str) -> str:
        """Replace UUIDs and numeric IDs with {id} placeholder."""
        import re
        # UUID pattern
        path = re.sub(
            r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}",
            "{id}", path, flags=re.IGNORECASE,
        )
        # Pure numeric IDs
        path = re.sub(r"/\d+", "/{id}", path)
        return path


# ── Convenience helpers ───────────────────────────────────────────

def record_analysis_complete(duration_seconds: float, success: bool) -> None:
    status = "success" if success else "failed"
    ANALYSIS_JOBS.labels(status=status).inc()
    if success and duration_seconds > 0:
        ANALYSIS_DURATION.observe(duration_seconds)


def record_dataset_upload(extension: str, size_bytes: int) -> None:
    ext = extension.lstrip(".").lower()
    DATASETS_UPLOADED.labels(extension=ext).inc()
    DATASET_SIZE.observe(size_bytes)


def record_ollama_call(model: str, duration_seconds: float, success: bool) -> None:
    status = "success" if success else "error"
    OLLAMA_REQUESTS.labels(model=model, status=status).inc()
    if success:
        OLLAMA_DURATION.labels(model=model).observe(duration_seconds)


def update_db_pool_stats(pool_size: int, checked_out: int) -> None:
    DB_POOL_SIZE.set(pool_size)
    DB_POOL_CHECKED_OUT.set(checked_out)


def record_auth(success: bool) -> None:
    AUTH_ATTEMPTS.labels(outcome="success" if success else "failure").inc()


# ── /metrics endpoint ─────────────────────────────────────────────

async def metrics_endpoint(request: Request) -> Response:
    """FastAPI route handler for Prometheus scrape endpoint."""
    data = generate_latest(registry)
    return Response(content=data, media_type=CONTENT_TYPE_LATEST)
