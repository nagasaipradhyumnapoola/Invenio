"""Rediscovery test: can the agents find a known breakthrough using only older papers?"""

import asyncio
from types import SimpleNamespace

import pytest
from httpx import ASGITransport, AsyncClient

from app.core import rate_limit
from app.cross_domain import rediscovery as rd
from app.cross_domain.mechanisms import infer_domain_group
from app.main import app

CASE = rd.CASES[0]


def _card(field, year=1950, text=""):
    paper = SimpleNamespace(id="p", title="Old paper", year=year, url="u")
    return SimpleNamespace(target_domain=field, target_papers=[paper], emergent_topic_name=text, headline="",
                           why_it_connects="", how_it_works="", what_it_could_become="", research_question="")


def _grade(cards):
    return rd.grade(CASE, SimpleNamespace(possibilities=cards, agent_basis={"scout": "rules"}))


def test_first_case_is_machine_learning_to_neuroscience():
    assert CASE.topic == "machine learning" and CASE.cutoff_year == 1955
    assert "neuroscience" in CASE.expected_fields


def test_cases_are_valid():
    assert len({c.id for c in rd.CASES}) == len(rd.CASES) >= 5
    for case in rd.CASES:
        assert case.cutoff_year < case.breakthrough_year
        # The scouts skip the topic's own discipline, so the answer must lie outside it
        assert infer_domain_group(case.topic) not in {infer_domain_group(f) for f in case.expected_fields} - {"general"}


def test_pass_needs_the_field_in_the_top_five():
    others = [_card(f"field {i}") for i in range(5)]
    assert _grade([_card("neuroscience")] + others).passed
    late = _grade(others + [_card("neuroscience")])
    assert not late.passed and late.rank == 6


@pytest.mark.parametrize("year", [1990, None])
def test_pass_needs_a_paper_from_before_the_cutoff(year):
    result = _grade([_card("neuroscience", year=year)])
    assert not result.passed and result.rank == 1 and result.evidence == []


def test_missing_field_fails():
    result = _grade([_card("polymer science")])
    assert not result.passed and result.rank is None


def test_future_wording_is_flagged():
    assert _grade([_card("neuroscience", text="Backpropagation nets")]).future_terms == ["backpropagation"]


def test_random_chance_is_reported():
    assert 0 < _grade([]).chance_of_passing_randomly < 0.5


def test_api_lists_and_runs_cases(monkeypatch):
    rate_limit.reset()
    seen = {}

    async def _explore(self, topic, **kwargs):
        seen.update(topic=topic, **kwargs)
        return SimpleNamespace(possibilities=[_card("neuroscience")], agent_basis={})

    monkeypatch.setattr(rd.InterdisciplinaryRadar, "explore", _explore)

    async def _go():
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            base = "/api/v1/correlation/rediscovery"
            return (await client.get(f"{base}/cases"), await client.post(base, json={"case_id": CASE.id}),
                    await client.post(base, json={"case_id": "nope"}))

    listed, ran, missing = asyncio.run(_go())
    assert listed.status_code == 200 and len(listed.json()) == len(rd.CASES)
    assert ran.status_code == 200 and ran.json()["passed"] is True
    assert seen["max_year"] == 1955
    assert missing.status_code == 404


def test_explore_accepts_a_1900s_cutoff():
    from app.routers.correlation import ExploreTopicRequest

    assert ExploreTopicRequest(topic="machine learning", max_year=1905).max_year == 1905


def test_result_says_when_openalex_is_unavailable(monkeypatch):
    from app.cross_domain import radar

    async def _nothing(*args, **kwargs):
        return [], None, {}

    async def _empty(*args, **kwargs):
        return []

    monkeypatch.setattr(radar, "guided_multi_source_search", _nothing)
    engine = radar.InterdisciplinaryRadar()
    monkeypatch.setattr(engine.scout, "discover_swanson_bridges", _empty)
    result = asyncio.run(engine.explore("machine learning", max_year=1955, llm_provider="none"))
    assert any("OpenAlex" in w for w in result.source_warnings)
