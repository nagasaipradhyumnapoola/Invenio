"""Keeping a run inside the time the host allows, and being plain about what was cut."""

import asyncio
import json

import httpx
import pytest

from app.core import http_client
from app.cross_domain import discovery_agents as da
from app.cross_domain import radar, web_search
from test_discovery_agents import NEURO, SEED, _brief, _offline_radar, _paper


@pytest.fixture(autouse=True)
def _forget_pauses():
    http_client.resume_all()
    yield
    http_client.resume_all()


def _client(monkeypatch, handler):
    client = httpx.AsyncClient(
        transport=httpx.MockTransport(handler),
        event_hooks={"request": [http_client.stop_if_paused], "response": [http_client.note_pause]},
    )
    monkeypatch.setattr(web_search, "get_http_client", lambda: client)


def test_a_source_that_names_a_long_wait_is_left_alone(monkeypatch):
    asked = []

    def handler(request):
        asked.append(request.url.host)
        return httpx.Response(429, headers={"Retry-After": "29417"})

    _client(monkeypatch, handler)

    async def _go():
        return [await web_search.search_openalex_safe(q) for q in ("a", "b", "c")]

    assert asyncio.run(_go()) == [([], None)] * 3  # unknown, never zero
    assert asked == ["api.openalex.org"]


def test_one_paused_source_does_not_stop_the_others(monkeypatch):
    def handler(request):
        if "openalex" in request.url.host:
            return httpx.Response(429, headers={"Retry-After": "900"})
        return httpx.Response(200, json={"resultList": {"result": [{"id": "1", "title": "Nerves", "pubYear": "1949"}]}})

    _client(monkeypatch, handler)

    async def _go():
        await web_search.search_openalex_safe("a")
        return await web_search.search_europepmc("a", max_year=1955)

    assert [p.title for p in asyncio.run(_go())] == ["Nerves"]


def test_arxiv_is_not_asked_for_papers_older_than_itself(monkeypatch):
    asked = []
    _client(monkeypatch, lambda request: asked.append(request.url.host) or httpx.Response(200, json={}))
    assert asyncio.run(web_search.search_arxiv_safe("neural", max_year=1990)) == []
    assert asked == []


def test_crossref_waits_and_asks_again_after_a_refusal(monkeypatch):
    replies = [httpx.Response(429), httpx.Response(200, json={"message": {"items": [
        {"title": ["Nerves"], "issued": {"date-parts": [[1948]]}, "DOI": "10.1/a"}]}})]
    _client(monkeypatch, lambda request: replies.pop(0))
    monkeypatch.setattr(web_search, "CROSSREF_PAUSE_SECONDS", 0)
    assert len(asyncio.run(web_search.search_crossref_safe("nerves", max_year=1955))) == 1


def test_search_with_and_without_crossref_are_remembered_apart(monkeypatch):
    def handler(request):
        if "crossref" in request.url.host:
            return httpx.Response(200, json={"message": {"items": [
                {"title": ["Nerves and habit"], "issued": {"date-parts": [[1948]]}, "DOI": "10.1/a"}]}})
        return httpx.Response(200, json={"resultList": {"result": [{"id": "1", "title": "Nerves", "pubYear": "1949"}]}})

    _client(monkeypatch, handler)

    async def _go():
        first = await web_search.guided_multi_source_search("nerve cache case", max_year=1955, use_crossref=False)
        return first, await web_search.guided_multi_source_search("nerve cache case", max_year=1955)

    without, with_it = asyncio.run(_go())
    assert (len(without[0]), len(with_it[0])) == (1, 2)


# ── Search time limit ───────────────────────────────────────

def test_fields_that_are_too_slow_are_reported_not_waited_for(monkeypatch):
    engine, _ = _offline_radar(monkeypatch)

    async def _search(query, limit=10, max_year=None, prefer_epmc=True, use_crossref=True):
        if query == "machine learning":
            return SEED, None, {}
        if query.startswith("nervous system") or query.endswith("neuroscience"):
            return NEURO, 40, {}
        await asyncio.sleep(30)

    monkeypatch.setattr(radar, "guided_multi_source_search", _search)
    monkeypatch.setattr(radar, "run_limits", lambda: radar.RunLimits(before_search=1, search=0.3, least_search=0.3, total=5, per_call=1))
    result = asyncio.run(asyncio.wait_for(engine.explore("machine learning", max_year=1955), timeout=6))
    assert [c.target_domain for c in result.possibilities] == ["neuroscience"]
    late = [r for r in result.rejected_candidates if "in time" in r["reason"]]
    assert late and "neuroscience" not in {r["domain"] for r in late}


def test_a_field_keeps_its_first_papers_when_the_wider_search_is_too_slow(monkeypatch):
    engine, _ = _offline_radar(monkeypatch)

    async def _search(query, limit=10, max_year=None, prefer_epmc=True, use_crossref=True):
        if query == "machine learning":
            return SEED, None, {}
        if use_crossref:  # the second, wider pass
            await asyncio.sleep(30)
        return (NEURO[:1], 40, {}) if query.startswith("nervous system") else ([_paper("z", "Bookkeeping")], 3, {})

    monkeypatch.setattr(radar, "guided_multi_source_search", _search)
    monkeypatch.setattr(radar, "run_limits", lambda: radar.RunLimits(before_search=1, search=0.5, least_search=0.5, total=5, per_call=1))
    result = asyncio.run(asyncio.wait_for(engine.explore("machine learning", max_year=1955), timeout=6))
    # Judged on the one paper it had, rather than dropped for being slow or for having none
    reason = next(r["reason"] for r in result.rejected_candidates if r["domain"] == "neuroscience")
    assert "in time" not in reason and "None of the papers" not in reason


def test_a_hosted_run_ends_before_the_host_stops_it():
    from pathlib import Path

    config = json.loads((Path(__file__).resolve().parents[2] / "vercel.json").read_text(encoding="utf-8"))
    host_limit = config["services"]["backend"]["functions"]["app/main.py"]["maxDuration"]
    assert radar.run_limits().total + 30 <= host_limit


# ── AI calls ────────────────────────────────────────────────

def _session(monkeypatch, replies, **kwargs):
    calls = []

    async def _complete(provider, key, prompt):
        calls.append(prompt)
        reply = replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply

    monkeypatch.setattr(da, "complete_json", _complete)
    monkeypatch.setattr(da, "RETRY_PAUSE_SECONDS", 0)
    return da.LLMSession("openai", "k", budget_seconds=30, **kwargs), calls


def _status(code):
    request = httpx.Request("POST", "https://example.org")
    return httpx.HTTPStatusError("x", request=request, response=httpx.Response(code, request=request))


@pytest.mark.parametrize("failure", [_status(502), json.JSONDecodeError("x", "y", 0), httpx.ConnectError("x")])
def test_a_brief_ai_failure_is_tried_once_more(monkeypatch, failure):
    session, calls = _session(monkeypatch, [failure, {"ok": 1}])
    assert asyncio.run(session.ask("problem", "p")) == {"ok": 1}
    assert len(calls) == 2
    assert session.trouble is None


@pytest.mark.parametrize("code, words", [(429, "limit"), (401, "key"), (403, "key"), (404, "model")])
def test_a_lasting_ai_failure_is_not_repeated_and_is_explained(monkeypatch, code, words):
    session, calls = _session(monkeypatch, [_status(code), _status(code), {"ok": 1}])
    assert asyncio.run(session.ask("problem", "p")) is None
    assert len(calls) == 1
    assert words in session.trouble


def test_the_researcher_is_told_why_the_ai_did_not_answer(monkeypatch):
    session, _ = _session(monkeypatch, [_status(429)] * 20)
    engine, _ = _offline_radar(monkeypatch, session)
    result = asyncio.run(engine.explore("machine learning", max_year=1955))
    assert any("limit" in w and "AI" in w for w in result.source_warnings)


def test_many_ideas_are_split_so_one_slow_answer_does_not_lose_them_all():
    briefs = [_brief().model_copy(update={"id": f"c{i}"}) for i in range(6)]

    class Halting:
        async def ask(self, agent, prompt):
            if agent == "historian":
                return {"later": []}
            if '"c0"' in prompt:
                return None
            return {"rows": [{"card_id": "c5", "seed_concept": "weight", "field_concept": "synapse",
                              "explanation": "e", "where_it_breaks": "w", "paper_ids": ["n1"]}]}

    assert set(asyncio.run(da.translate("ml", briefs, 1955, Halting()))) == {"c5"}


def test_the_translator_and_predictor_work_at_the_same_time(monkeypatch):
    cid = radar.card_id("machine learning", "neuroscience")
    log = []

    class Slow:
        async def ask(self, agent, prompt):
            log.append(("start", agent))
            await asyncio.sleep(0.05)
            log.append(("end", agent))
            if agent == "problem":
                return {"needs": [{"statement": "Machines need rules by hand", "function": "adaptive_plasticity"}]}
            if agent == "predictor":
                return {"items": [{"card_id": cid, "new_field": "Nerve nets", "prediction": "Nets learn.",
                                   "first_experiment": "Build one", "falsifier": "No gain", "paper_ids": ["n2"]}]}
            return {"later": []} if agent == "historian" else None

    engine, _ = _offline_radar(monkeypatch, Slow())
    result = asyncio.run(engine.explore("machine learning", max_year=1955))
    assert log.index(("start", "predictor")) < log.index(("end", "translator"))
    assert result.possibilities[0].emergent_topic_name == "Nerve nets"


def test_a_short_wait_asked_by_the_ai_provider_is_respected(monkeypatch):
    busy = _status(429)
    busy.response.headers["Retry-After"] = "0"
    session, calls = _session(monkeypatch, [busy, {"ok": 1}])
    assert asyncio.run(session.ask("problem", "p")) == {"ok": 1}
    assert len(calls) == 2


def test_a_result_with_full_publication_dates_reaches_the_page(monkeypatch):
    """OpenAlex papers carry a real date, which plain JSON cannot hold."""
    from datetime import date

    from fastapi.testclient import TestClient

    from app.main import app
    from app.routers import correlation

    dated = [p.model_copy(update={"published_at": date(1950, 3, 1)}) for p in NEURO]
    engine, _ = _offline_radar(monkeypatch)

    async def _search(query, limit=10, max_year=None, prefer_epmc=True, use_crossref=True):
        return (dated, 40, {}) if query.startswith("nervous system") else (SEED, None, {})

    monkeypatch.setattr(radar, "guided_multi_source_search", _search)
    monkeypatch.setattr(correlation, "InterdisciplinaryRadar", lambda: engine)
    body = TestClient(app).post(
        "/api/v1/correlation/explore/stream", json={"topic": "machine learning", "max_year": 1955, "llm_provider": "none"}
    ).text
    assert "event: error" not in body
    assert "event: result" in body and "1950-03-01" in body


def test_trends_are_looked_up_only_for_the_ideas_that_are_shown(monkeypatch):
    from app.cross_domain.models import YearTrendPoint

    asked = []
    engine, _ = _offline_radar(monkeypatch)

    async def _trend(query, max_year=None):
        asked.append(query)
        return [YearTrendPoint(year=1950, count=3)]

    monkeypatch.setattr(radar, "fetch_intersection_trend", _trend)
    result = asyncio.run(engine.explore("machine learning", max_year=1955))
    assert asked == ["machine learning neuroscience"]
    assert result.possibilities[0].intersection_trend[0].count == 3
