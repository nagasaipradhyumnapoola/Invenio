"""
Shared HTTP Client with connection pooling and timeouts.
Used by all providers.
"""

import time

import httpx
from typing import AsyncGenerator, Dict
from app.core.config import settings

# Global client instance
_client: httpx.AsyncClient | None = None

async def add_openalex_key(request: httpx.Request) -> None:
    """Send the key in a header, and only to OpenAlex, so it never appears in a logged URL."""
    if settings.OPENALEX_API_KEY and request.url.host == httpx.URL(settings.OPENALEX_BASE_URL).host:
        request.headers["Authorization"] = f"Bearer {settings.OPENALEX_API_KEY}"


# A source that names a wait longer than this is not asked again until it is over
_SHORT_WAIT_SECONDS = 3.0
_LONGEST_PAUSE_SECONDS = 3600.0
_paused_until: Dict[str, float] = {}


class SourcePaused(httpx.RequestError):
    """This source told us earlier to come back later."""


async def note_pause(response: httpx.Response) -> None:
    """Remember how long a source asked us to stay away, such as when its daily budget is used up."""
    wait = response.headers.get("Retry-After", "")
    if response.status_code == 429 and wait.isdigit() and int(wait) > _SHORT_WAIT_SECONDS:
        _paused_until[response.request.url.host] = time.monotonic() + min(int(wait), _LONGEST_PAUSE_SECONDS)


async def stop_if_paused(request: httpx.Request) -> None:
    if _paused_until.get(request.url.host, 0) > time.monotonic():
        raise SourcePaused(f"{request.url.host} asked us to wait", request=request)


def resume_all() -> None:
    _paused_until.clear()


def get_http_client() -> httpx.AsyncClient:
    """
    Returns a singleton httpx.AsyncClient configured for external API calls.
    Must be called inside an async context (e.g. from a FastAPI endpoint).
    """
    global _client
    if _client is None:
        _client = httpx.AsyncClient(
            timeout=settings.HTTP_TIMEOUT_SECONDS,
            headers={"User-Agent": f"InvenioResearchBot/0.1 ({settings.OPENALEX_EMAIL})"},
            follow_redirects=True,
            event_hooks={"request": [stop_if_paused, add_openalex_key], "response": [note_pause]},
        )
    return _client

async def close_http_client() -> None:
    """Closes the global HTTP client on application shutdown."""
    global _client
    if _client is not None:
        await _client.aclose()
        _client = None

# Dependency for FastAPI
async def get_client_dependency() -> AsyncGenerator[httpx.AsyncClient, None]:
    yield get_http_client()
