"""Finding papers from before abstracts, keywords and OpenAlex keys were common."""

import asyncio

import httpx

from app.core import http_client
from app.cross_domain import discovery_agents as da
from app.cross_domain import web_search

EPMC_REPLY = {
    "resultList": {
        "result": [
            {"id": "1", "title": "Learning in the nervous system", "pubYear": "1949"},
            {"id": "2", "title": "Conditioned reflexes", "pubYear": "1950", "abstractText": "Dogs learned."},
        ]
    }
}
CROSSREF_REPLY = {
    "message": {
        "items": [
            {"title": ["The nervous system and learning"], "issued": {"date-parts": [[1948, 3]]}, "DOI": "10.1/a"},
            {"title": ["A reprint"], "issued": {"date-parts": [[1999]]}, "DOI": "10.1/b"},
            {"title": ["No date"], "issued": {"date-parts": [[None]]}, "DOI": "10.1/c"},
            {"title": [], "issued": {"date-parts": [[1940]]}, "DOI": "10.1/d"},
        ]
    }
}


def _use_transport(monkeypatch, handler):
    client = httpx.AsyncClient(
        transport=httpx.MockTransport(handler), event_hooks={"request": [http_client.add_openalex_key]}
    )
    monkeypatch.setattr(web_search, "get_http_client", lambda: client)


def _reply(epmc=EPMC_REPLY, crossref=CROSSREF_REPLY):
    def handler(request):
        if "ebi.ac.uk" in request.url.host:
            return httpx.Response(200, json=epmc)
        if "crossref" in request.url.host:
            return httpx.Response(200, json=crossref)
        return httpx.Response(429)

    return handler


def test_title_only_papers_are_kept_only_when_looking_at_the_past(monkeypatch):
    _use_transport(monkeypatch, _reply())
    past = asyncio.run(web_search.search_europepmc("learning", max_year=1955))
    assert [p.year for p in past] == [1949, 1950]
    present = asyncio.run(web_search.search_europepmc("learning"))
    assert [p.year for p in present] == [1950]


def test_crossref_drops_undated_untitled_and_later_works(monkeypatch):
    _use_transport(monkeypatch, _reply())
    papers = asyncio.run(web_search.search_crossref_safe("nervous system", max_year=1955))
    assert [(p.title, p.year) for p in papers] == [("The nervous system and learning", 1948)]


def test_past_search_works_while_openalex_is_out_of_budget(monkeypatch):
    _use_transport(monkeypatch, _reply())
    papers, total, sources = asyncio.run(
        web_search.guided_multi_source_search("nervous system learning crossref case", max_year=1955)
    )
    assert total is None  # unknown, not zero
    assert sources["crossref"] == 1
    assert {p.year for p in papers} == {1948, 1949, 1950}


def test_openalex_key_goes_only_to_openalex(monkeypatch):
    monkeypatch.setattr(http_client.settings, "OPENALEX_API_KEY", "secret")
    seen = {}

    def handler(request):
        seen[request.url.host] = request.headers.get("authorization")
        assert "secret" not in str(request.url)
        return httpx.Response(500)

    _use_transport(monkeypatch, handler)
    asyncio.run(web_search.search_openalex_safe("x"))
    asyncio.run(web_search.search_europepmc("x"))
    assert seen == {"api.openalex.org": "Bearer secret", "www.ebi.ac.uk": None}


def test_broader_search_uses_the_name_of_the_period():
    assert da.field_name("neuroscience", 1955) == "nervous system"
    assert da.field_name("neuroscience", None) == "neuroscience"


def test_escaped_markup_is_removed_from_titles():
    assert web_search._strip_html("The &lt;i&gt;M&lt;/i&gt; 7.4 earthquake &amp; tides") == "The M 7.4 earthquake & tides"


def test_teaching_papers_do_not_show_how_a_field_learns():
    from app.research.models import Paper

    lesson = Paper(id="a", title="Learning by escape room: neuroscience education for students", abstract="", url="", source="crossref")
    nerve = Paper(id="b", title="Learning changes synapses", abstract="", url="", source="crossref")
    assert da.solving_papers("adaptive_plasticity", [lesson, nerve], "machine learning") == [nerve]
    assert da.solving_papers("adaptive_plasticity", [lesson, nerve], "online education") == [lesson, nerve]


def test_court_cases_are_not_research_papers():
    assert web_search._is_court_case("THE AUTOMATIC WEIGHING MACHINE CO. V. THE COMBINED WEIGHING MACHINE CO.")
    assert web_search._is_court_case("Smith v. Acme Ltd")
    assert not web_search._is_court_case("Machine and brain")
    assert not web_search._is_court_case("Vitamin B v. vitamin C in maze learning")
    assert not web_search._is_court_case("CO adsorption: theory v. experiment")
