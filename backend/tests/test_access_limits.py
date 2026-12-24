"""Visitors must not spend the server's LLM key or flood the expensive endpoints."""

import asyncio

import pytest
from httpx import ASGITransport, AsyncClient

from app.core.config import settings
from app.main import app


@pytest.fixture
def server_keys(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "server-gemini")
    monkeypatch.setenv("OPENAI_API_KEY", "server-openai")


def _resolve(*args):
    from app.cross_domain.llm_access import resolve_llm

    return resolve_llm(*args)


@pytest.mark.parametrize("provider", [None, "none", "gemini", "openai"])
def test_server_keys_are_not_used_by_default(server_keys, provider):
    assert _resolve(provider, None) is None


def test_visitors_own_key_is_used(server_keys):
    assert _resolve("openai", "mine") == ("openai", "mine")


def test_server_keys_work_once_the_owner_opts_in(server_keys, monkeypatch):
    monkeypatch.setattr(settings, "ALLOW_SERVER_LLM_KEYS", True)
    assert _resolve("openai", None) == ("openai", "server-openai")
    assert _resolve(None, None) == ("gemini", "server-gemini")
    assert _resolve("none", None) is None


def test_gemini_key_is_never_placed_in_the_url(caplog):
    import httpx

    from app.cross_domain import llm_access

    seen = {}

    def _server(request):
        seen["url"], seen["key"] = str(request.url), request.headers.get("x-goog-api-key")
        return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": '{"a": 1}'}]}}]})

    result = asyncio.run(llm_access.complete_json("gemini", "secret", "hi", 0.2, transport=httpx.MockTransport(_server)))
    assert result == {"a": 1}
    assert "secret" not in seen["url"]
    assert seen["key"] == "secret"


def test_repeated_discovery_requests_are_rate_limited(monkeypatch):
    from app.core import rate_limit

    monkeypatch.setattr(settings, "RATE_LIMIT_DISCOVERY_PER_MINUTE", 2)
    rate_limit.reset()

    async def _go():
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            responses = [await client.post("/api/v1/workflow/run", json={"query": "  "}) for _ in range(3)]
            polling = await client.get("/api/v1/workflow/status/none")
            return responses, polling

    responses, polling = asyncio.run(_go())
    rate_limit.reset()
    assert [r.status_code for r in responses] == [400, 400, 429]
    assert int(responses[-1].headers["retry-after"]) > 0
    assert polling.status_code == 404
