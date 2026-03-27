"""
Structured JSON Logging
───────────────────────
Configures the entire application to emit structured JSON logs
readable by Loki, Elasticsearch, CloudWatch, Datadog, etc.

Every log record gets:
  timestamp     — ISO 8601 UTC
  level         — DEBUG / INFO / WARNING / ERROR / CRITICAL
  logger        — dotted module name
  message       — human-readable text
  request_id    — injected by RequestIDMiddleware (when available)
  environment   — from settings.environment
  service       — "datamind-backend"

Usage:
  from core.logging_config import setup_logging
  setup_logging()          # call once in main.py lifespan

  import logging
  log = logging.getLogger(__name__)
  log.info("Dataset uploaded", extra={"dataset_id": "abc", "size_mb": 12.4})
  # → {"timestamp": "...", "level": "INFO", "message": "Dataset uploaded",
  #    "dataset_id": "abc", "size_mb": 12.4, ...}
"""

from __future__ import annotations
import json
import logging
import sys
import traceback
from datetime import datetime, timezone
from typing import Any, Optional

import contextvars

# Per-request context variable — set by RequestIDMiddleware
_request_id_var: contextvars.ContextVar[Optional[str]] = contextvars.ContextVar(
    "request_id", default=None
)


def set_request_id(rid: str) -> None:
    _request_id_var.set(rid)


def get_request_id() -> Optional[str]:
    return _request_id_var.get()


# ── JSON Formatter ────────────────────────────────────────────────

class JsonFormatter(logging.Formatter):
    """
    Formats log records as single-line JSON objects.
    Extra fields passed via log.info(..., extra={...}) are merged
    into the top-level JSON object.
    """

    RESERVED = frozenset({
        "args", "created", "exc_info", "exc_text", "filename",
        "funcName", "levelname", "levelno", "lineno", "message",
        "module", "msecs", "msg", "name", "pathname", "process",
        "processName", "relativeCreated", "stack_info", "taskName",
        "thread", "threadName",
    })

    def __init__(self, environment: str = "development", service: str = "datamind-backend"):
        super().__init__()
        self.environment = environment
        self.service = service

    def format(self, record: logging.LogRecord) -> str:
        # Base fields
        payload: dict[str, Any] = {
            "timestamp":   datetime.fromtimestamp(record.created, tz=timezone.utc).isoformat(),
            "level":       record.levelname,
            "logger":      record.name,
            "message":     record.getMessage(),
            "service":     self.service,
            "environment": self.environment,
        }

        # Request ID (from context var)
        rid = get_request_id()
        if rid:
            payload["request_id"] = rid

        # Source location (only for WARNING+)
        if record.levelno >= logging.WARNING:
            payload["location"] = f"{record.pathname}:{record.lineno}"

        # Exception details
        if record.exc_info:
            payload["exception"] = {
                "type":    record.exc_info[0].__name__ if record.exc_info[0] else None,
                "message": str(record.exc_info[1]),
                "traceback": traceback.format_exception(*record.exc_info),
            }

        # Merge any extra fields (skip internal logging attributes)
        for key, value in record.__dict__.items():
            if key not in self.RESERVED and not key.startswith("_"):
                try:
                    json.dumps(value)    # only include JSON-serializable values
                    payload[key] = value
                except (TypeError, ValueError):
                    payload[key] = str(value)

        try:
            return json.dumps(payload, default=str, ensure_ascii=False)
        except Exception:
            return json.dumps({"level": "ERROR", "message": "Log serialization failed"})


# ── Request ID middleware ─────────────────────────────────────────

class RequestIDMiddleware:
    """
    ASGI middleware that generates a unique request ID for every
    incoming request and stores it in a context variable so all
    log statements within that request carry the same ID.
    """

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] in ("http", "websocket"):
            import uuid
            rid = scope.get("headers", {})
            # Check if client sends X-Request-ID; otherwise generate
            headers = dict(scope.get("headers", []))
            rid = headers.get(b"x-request-id", b"").decode() or str(uuid.uuid4())[:8]
            set_request_id(rid)

        await self.app(scope, receive, send)


# ── Setup function ────────────────────────────────────────────────

def setup_logging(
    level: str = "INFO",
    environment: str = "development",
    json_logs: bool = True,
) -> None:
    """
    Call once at application startup to configure structured logging.

    Args:
        level:       Minimum log level (DEBUG / INFO / WARNING / ERROR)
        environment: Injected into every log record
        json_logs:   If False, use plain text (useful for local dev)
    """
    root = logging.getLogger()
    root.setLevel(getattr(logging, level.upper(), logging.INFO))

    # Remove any existing handlers
    root.handlers.clear()

    handler = logging.StreamHandler(sys.stdout)

    if json_logs:
        handler.setFormatter(JsonFormatter(environment=environment))
    else:
        handler.setFormatter(
            logging.Formatter(
                "%(asctime)s  %(levelname)-8s  %(name)-40s  %(message)s",
                datefmt="%H:%M:%S",
            )
        )

    root.addHandler(handler)

    # Quiet noisy libraries
    for noisy in ("uvicorn.access", "sqlalchemy.engine", "httpx", "httpcore"):
        logging.getLogger(noisy).setLevel(logging.WARNING)

    logging.getLogger("datamind").setLevel(getattr(logging, level.upper(), logging.INFO))
    logging.getLogger(__name__).info(
        "Logging configured",
        extra={"json_logs": json_logs, "level": level, "environment": environment},
    )
