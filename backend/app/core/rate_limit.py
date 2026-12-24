"""Per-visitor request limits for endpoints that call external APIs.

Counters live in process memory, so each server instance enforces its own limit.
"""

import math
import time
from collections import deque
from typing import Deque, Dict, Tuple

from fastapi import HTTPException, Request

from app.core.config import settings
from app.core.store import is_serverless

WINDOW_SECONDS = 60
_MAX_TRACKED = 10_000
_hits: Dict[Tuple[str, str], Deque[float]] = {}


def reset() -> None:
    _hits.clear()


def _client_ip(request: Request) -> str:
    # Forwarding headers can be forged unless a trusted proxy (Vercel) sets them.
    if is_serverless():
        forwarded = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
        if forwarded:
            return forwarded
    return request.client.host if request.client else "unknown"


def _check(bucket: str, limit: int, request: Request) -> None:
    if limit <= 0:
        return
    now = time.monotonic()
    if len(_hits) > _MAX_TRACKED:
        for key in [k for k, times in _hits.items() if not times or now - times[-1] >= WINDOW_SECONDS]:
            del _hits[key]
    times = _hits.setdefault((bucket, _client_ip(request)), deque())
    while times and now - times[0] >= WINDOW_SECONDS:
        times.popleft()
    if len(times) >= limit:
        wait = max(1, math.ceil(WINDOW_SECONDS - (now - times[0])))
        raise HTTPException(
            status_code=429,
            detail=f"Too many requests. Try again in {wait} seconds.",
            headers={"Retry-After": str(wait)},
        )
    times.append(now)


async def limit_discovery(request: Request) -> None:
    _check("discovery", settings.RATE_LIMIT_DISCOVERY_PER_MINUTE, request)


async def limit_search(request: Request) -> None:
    _check("search", settings.RATE_LIMIT_SEARCH_PER_MINUTE, request)
