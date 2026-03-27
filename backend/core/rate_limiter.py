"""
Rate Limiting
─────────────
Sliding-window rate limiter backed by Redis (production) or an
in-process dict (development/testing — no Redis required).

Limits applied:
  • /api/auth/login           : 10 req / 60s per IP  (brute-force protection)
  • /api/auth/register        : 5  req / 60s per IP
  • /api/datasets/upload      : 20 req / 60s per user
  • /api/analysis/run         : 10 req / 60s per user
  • All other /api/* routes   : 120 req / 60s per user/IP

FastAPI dependency usage:
  @router.post("/login")
  async def login(
      request: Request,
      _: None = Depends(rate_limit("auth_login")),
  ):
      ...
"""

from __future__ import annotations
import asyncio
import logging
import time
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Optional

from fastapi import HTTPException, Request, status

logger = logging.getLogger(__name__)


# ── Rate limit rules ──────────────────────────────────────────────

@dataclass
class RateLimitRule:
    requests: int      # max requests allowed
    window:   int      # rolling window in seconds
    key_by:   str = "ip"  # "ip" | "user" | "user_or_ip"


RULES: dict[str, RateLimitRule] = {
    "auth_login":      RateLimitRule(requests=10,  window=60,  key_by="ip"),
    "auth_register":   RateLimitRule(requests=5,   window=60,  key_by="ip"),
    "dataset_upload":  RateLimitRule(requests=20,  window=60,  key_by="user_or_ip"),
    "analysis_run":    RateLimitRule(requests=10,  window=60,  key_by="user_or_ip"),
    "default":         RateLimitRule(requests=120, window=60,  key_by="user_or_ip"),
}


# ── In-process store (dev/test — no Redis) ────────────────────────

class InProcessStore:
    """
    Thread-safe in-process sliding window counter.
    Timestamps are stored per key; old entries pruned on each check.
    Not suitable for multi-process deployments — use RedisStore for prod.
    """

    def __init__(self):
        self._lock  = asyncio.Lock()
        self._store: dict[str, list[float]] = defaultdict(list)

    async def is_allowed(self, key: str, limit: int, window: int) -> tuple[bool, int]:
        """
        Returns (allowed: bool, remaining: int).
        remaining = how many requests left in the current window.
        """
        now = time.monotonic()
        cutoff = now - window

        async with self._lock:
            timestamps = self._store[key]

            # Prune expired timestamps
            while timestamps and timestamps[0] < cutoff:
                timestamps.pop(0)

            if len(timestamps) >= limit:
                return False, 0

            timestamps.append(now)
            return True, limit - len(timestamps)

    async def reset(self, key: str) -> None:
        async with self._lock:
            self._store.pop(key, None)


# ── Redis store (production) ──────────────────────────────────────

class RedisStore:
    """
    Sliding window rate limiter using Redis sorted sets.
    Each key maps to a sorted set of timestamps.
    """

    def __init__(self, redis_url: str):
        import redis.asyncio as aioredis
        self._redis = aioredis.from_url(redis_url, decode_responses=False)

    async def is_allowed(self, key: str, limit: int, window: int) -> tuple[bool, int]:
        now = time.time()
        cutoff = now - window
        rkey = f"rl:{key}"

        pipe = self._redis.pipeline()
        pipe.zremrangebyscore(rkey, 0, cutoff)
        pipe.zadd(rkey, {str(now): now})
        pipe.zcard(rkey)
        pipe.expire(rkey, window + 1)
        results = await pipe.execute()

        count = results[2]
        if count > limit:
            return False, 0
        return True, limit - count

    async def reset(self, key: str) -> None:
        await self._redis.delete(f"rl:{key}")


# ── Limiter singleton ─────────────────────────────────────────────

_store: Optional[InProcessStore | RedisStore] = None


def get_store() -> InProcessStore | RedisStore:
    global _store
    if _store is None:
        try:
            from core.config import settings
            if hasattr(settings, "redis_url") and settings.redis_url:
                _store = RedisStore(settings.redis_url)
                logger.info("Rate limiter using Redis backend")
            else:
                raise AttributeError("no redis_url")
        except Exception:
            _store = InProcessStore()
            logger.info("Rate limiter using in-process backend (dev mode)")
    return _store


# ── FastAPI dependency factory ────────────────────────────────────

def rate_limit(rule_name: str = "default"):
    """
    FastAPI dependency factory.

    Usage:
        @router.post("/run")
        async def run(
            request: Request,
            _: None = Depends(rate_limit("analysis_run")),
        ):
            ...
    """
    rule = RULES.get(rule_name, RULES["default"])

    async def _check(request: Request) -> None:
        store = get_store()

        # Determine the rate-limit key
        user_id = getattr(request.state, "user_id", None)
        ip = _get_client_ip(request)

        if rule.key_by == "ip":
            key = f"ip:{ip}:{rule_name}"
        elif rule.key_by == "user" and user_id:
            key = f"user:{user_id}:{rule_name}"
        else:
            key = f"{'user:' + user_id if user_id else 'ip:' + ip}:{rule_name}"

        allowed, remaining = await store.is_allowed(key, rule.requests, rule.window)

        if not allowed:
            logger.warning(
                "Rate limit exceeded",
                extra={"key": key, "rule": rule_name, "ip": ip},
            )
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"Rate limit exceeded. Max {rule.requests} requests per {rule.window}s.",
                headers={"Retry-After": str(rule.window)},
            )

    return _check


def _get_client_ip(request: Request) -> str:
    """Extract real client IP, respecting X-Forwarded-For from nginx."""
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    if request.client:
        return request.client.host
    return "unknown"
