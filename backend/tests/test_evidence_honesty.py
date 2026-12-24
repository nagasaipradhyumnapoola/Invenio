"""Missing evidence must be reported as missing, never replaced with invented data."""

import asyncio

import pytest

from app.cross_domain import agents
from app.cross_domain.critic import evaluate_skeptic_deterministic
from app.research.models import Author, Paper
from app.services.research import ResearchService


def _paper(pid: str, title: str, abstract: str) -> Paper:
    return Paper(
        id=pid, title=title, abstract=abstract, authors=[Author(name="A")], journal="J", year=2024,
        url=f"https://example.org/{pid}", citation_count=3, keywords=[], source="openalex",
    )


PAPERS_A = [_paper("a1", "Synaptic plasticity", "Hebbian synaptic plasticity and adaptive learning rule feedback.")]
PAPERS_B = [_paper("b1", "Gradient descent", "Backpropagation weight update with gradient descent and feedback.")]


def _analyze(count_inter):
    return agents.AnalogyCorrelationAgent().analyze(
        "neurology", "machine learning", PAPERS_A, PAPERS_B, count_a=1, count_b=1, count_inter=count_inter
    )


def _verdict(count, stage):
    return evaluate_skeptic_deterministic("a", "b", 0.9, 0.7, count, stage, [], [], [], [], [])


def test_search_with_no_results_returns_no_papers(monkeypatch):
    service = ResearchService()

    async def _nothing(**kwargs):
        return []

    monkeypatch.setattr(service.registry, "search_all", _nothing)
    result = asyncio.run(service.search_papers("anything"))
    assert result.papers == []
    assert result.total == 0


def test_failed_openalex_count_is_unknown_not_zero(monkeypatch):
    async def _down(params, retries=1):
        return None

    monkeypatch.setattr(agents, "_openalex_get", _down)
    assert asyncio.run(agents.fetch_openalex_count("count outage probe")) is None


def test_real_zero_count_is_still_zero(monkeypatch):
    async def _zero(params, retries=1):
        return {"meta": {"count": 0}}

    monkeypatch.setattr(agents, "_openalex_get", _zero)
    assert asyncio.run(agents.fetch_openalex_count("real zero probe")) == 0


def test_fetch_pair_keeps_unknown_intersection_unknown(monkeypatch):
    async def _no_count(*args, **kwargs):
        return None

    async def _no_trend(*args, **kwargs):
        return []

    async def _corpus(self, query, limit=16, max_year=None):
        return PAPERS_B

    monkeypatch.setattr(agents, "fetch_openalex_count", _no_count)
    monkeypatch.setattr(agents, "fetch_intersection_trend", _no_trend)
    monkeypatch.setattr(agents.MultiDomainResearchAgent, "fetch_corpus", _corpus)
    result = asyncio.run(agents.MultiDomainResearchAgent().fetch_pair("a", "b", pre_fetched_a=PAPERS_A))
    assert result[5] is None


def test_unknown_count_gives_unverified_stage_and_no_novelty_claim():
    result = _analyze(None)
    assert result["white_space_novelty"] is None
    assert result["maturity_stage"] == "unverified"
    # An outage must not score as well as a confirmed empty intersection.
    assert result["opportunity_score"] < _analyze(0)["opportunity_score"]
    assert "unverified" in result["gaps"][0].description


def test_opportunities_can_carry_an_unknown_count():
    result = _analyze(None)
    opportunities = agents.HypothesisSynthesisAgent().synthesize(
        domain_a="neurology", domain_b="machine learning", domain_distance=result["domain_distance"],
        analogy_score=result["analogy_score"], white_space_novelty=None,
        opportunity_score=result["opportunity_score"], maturity_stage="unverified", intersection_count=None,
        mechanism_matches=result["mechanism_matches"], bridges=result["bridges"], lim_method_pairs=[],
        intersection_papers=[],
    )
    assert opportunities
    assert all(o.existing_intersection_count is None for o in opportunities)


def test_skeptic_gives_no_credit_for_an_unknown_count():
    unknown = _verdict(None, "unverified")
    known = _verdict(100, "white-space")
    assert not any("Few people work" in s for s in unknown.strengths)
    assert any("cannot tell whether this is new" in c for c in unknown.critiques)
    assert unknown.rigor_score == pytest.approx(known.rigor_score - 0.08)


def test_radar_passes_unknown_count_through_to_skeptic(monkeypatch):
    from app.cross_domain import radar

    async def _search(query, limit=10, max_year=None, prefer_epmc=False, use_crossref=True):
        if query == "neurology":
            return PAPERS_A, None, {"openalex": 1}
        # Titles repeat the query, so the papers count as being about the searched field
        return [p.model_copy(update={"title": f"{query}: {p.title}"}) for p in PAPERS_B], None, {"openalex": 1}

    async def _none(*args, **kwargs):
        return None

    async def _empty(*args, **kwargs):
        return []

    monkeypatch.setattr(radar, "guided_multi_source_search", _search)
    monkeypatch.setattr(radar, "fetch_wikipedia_summary", _none)
    monkeypatch.setattr(radar, "fetch_wikipedia_links", _empty)
    monkeypatch.setattr(radar, "fetch_intersection_trend", _empty)
    monkeypatch.setattr(radar, "find_shared_citations", _empty)
    engine = radar.InterdisciplinaryRadar()
    monkeypatch.setattr(engine.scout, "discover_swanson_bridges", _empty)

    result = asyncio.run(engine.explore("neurology", max_results=3, llm_provider="none"))
    assert result.possibilities
    for card in result.possibilities:
        assert card.existing_intersection_count is None
        assert not any("Few people work" in s for s in card.skeptic_verdict.strengths)
