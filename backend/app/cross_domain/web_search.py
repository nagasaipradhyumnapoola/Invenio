"""
Guided multi-source literature & web context search (zero API keys required).

Sources:
  - Europe PMC   (very generous free API, full abstracts & citation counts)
  - Wikipedia    (fast, reliable authoritative summaries for bridge grounding)
  - arXiv        (preprints across CS, physics, math, q-bio, econ)
  - OpenAlex     (primary scholarly index & intersection hit counts, with 429 resilience)
  - Crossref     (old literature, and the fallback when OpenAlex is unavailable)
"""

import asyncio
import html
import logging
import re
import urllib.parse
import xml.etree.ElementTree as ET
from typing import Any, Dict, List, Optional, Tuple

from app.core.config import settings
from app.core.http_client import get_http_client
from app.cross_domain.text_math import TTLCache
from app.research.deduplicator import Deduplicator
from app.research.models import Author, Paper
from app.research.providers.openalex import OpenAlexProvider
from app.research.ranking import RankingEngine

logger = logging.getLogger(__name__)

_GUIDED_CACHE = TTLCache(ttl_seconds=1200, max_size=256)
_WIKI_CACHE = TTLCache(ttl_seconds=3600, max_size=256)
_oa_provider = OpenAlexProvider()
ARXIV_FIRST_YEAR = 1991
# One slow source must not hold up the others
_SLOWEST_SOURCE_SECONDS = 10.0
CROSSREF_PAUSE_SECONDS = 1.0
# Crossref allows three requests at a time in its polite pool
_crossref_slots = asyncio.Semaphore(3)


def _strip_html(text: str) -> str:
    plain = re.sub(r"</?[a-zA-Z][^>]*>", " ", html.unescape(text or ""))
    return re.sub(r"\s+", " ", plain).strip()


async def fetch_wikipedia_summary(topic: str) -> Optional[Dict[str, str]]:
    """Fetch a crisp authoritative Wikipedia summary for grounding & UX context."""
    key = topic.lower().strip()
    cached = _WIKI_CACHE.get(key)
    if cached is not None:
        return cached

    client = get_http_client()
    try:
        search_resp = await client.get(
            "https://en.wikipedia.org/w/api.php",
            params={
                "action": "opensearch",
                "search": topic,
                "limit": 1,
                "namespace": 0,
                "format": "json",
            },
            headers={"User-Agent": f"InvenioResearchBot/0.2 ({settings.OPENALEX_EMAIL})"},
        )
        if search_resp.status_code != 200:
            return None
        data = search_resp.json()
        titles = data[1] if len(data) > 1 else []
        if not titles:
            return None
        title = titles[0]
        sum_resp = await client.get(
            f"https://en.wikipedia.org/api/rest_v1/page/summary/{urllib.parse.quote(title)}",
            headers={"User-Agent": f"InvenioResearchBot/0.2 ({settings.OPENALEX_EMAIL})"},
        )
        if sum_resp.status_code != 200:
            return None
        s = sum_resp.json()
        result = {
            "title": s.get("title", title),
            "summary": (s.get("extract") or "")[:420].strip(),
            "url": (s.get("content_urls", {}).get("desktop", {}).get("page")) or f"https://en.wikipedia.org/wiki/{urllib.parse.quote(title)}",
        }
        _WIKI_CACHE.set(key, result)
        return result
    except Exception as e:
        logger.debug(f"Wikipedia summary skipped for '{topic}': {e}")
        return None


async def fetch_wikipedia_links(topic: str, limit: int = 12) -> List[str]:
    """
    Fetch outgoing Wikipedia links for a topic to discover unexpected
    cross-disciplinary concepts across the open web (zero API key, zero 429s).
    """
    key = f"links:{topic.lower().strip()}"
    cached = _WIKI_CACHE.get(key)
    if cached is not None:
        return cached

    client = get_http_client()
    skip_words = (
        "isbn", "doi", "identifier", "list of", "history of", "outline of",
        "portal:", "category:", "wikipedia:", "arxiv", "pmid", "s2cid",
        "united states", "university", "journal", "proceedings", "international",
    )
    try:
        search_resp = await client.get(
            "https://en.wikipedia.org/w/api.php",
            params={"action": "opensearch", "search": topic, "limit": 1, "namespace": 0, "format": "json"},
            headers={"User-Agent": f"InvenioResearchBot/0.2 ({settings.OPENALEX_EMAIL})"},
        )
        if search_resp.status_code != 200:
            return []
        titles = search_resp.json()[1] if len(search_resp.json()) > 1 else []
        if not titles:
            return []
        page_title = titles[0]
        found: List[str] = []
        seen_low = set()
        topic_low = topic.lower()
        headers = {"User-Agent": f"InvenioResearchBot/0.2 ({settings.OPENALEX_EMAIL})"}

        # 1. Prefer Wikipedia's semantic related-pages API (avoids alphabetical 'A...' link bias)
        related_url = f"https://en.wikipedia.org/api/rest_v1/page/related/{urllib.parse.quote(page_title.replace(' ', '_'))}"
        rel_resp = await client.get(related_url, headers=headers)
        if rel_resp.status_code == 200:
            for item in rel_resp.json().get("pages", []) or []:
                t = (item.get("title") or "").replace("_", " ").strip()
                t_low = t.lower()
                if not t or len(t) < 5 or len(t) > 42 or "(" in t:
                    continue
                if t_low in topic_low or topic_low in t_low or t_low in seen_low:
                    continue
                if any(sw in t_low for sw in skip_words):
                    continue
                if any(ch.isdigit() for ch in t):
                    continue
                seen_low.add(t_low)
                found.append(t)
                if len(found) >= limit:
                    break

        # 2. Fallback: sample outgoing links evenly across the full list (not just A-prefixed titles)
        if len(found) < max(4, limit // 2):
            links_resp = await client.get(
                "https://en.wikipedia.org/w/api.php",
                params={
                    "action": "query",
                    "titles": page_title,
                    "prop": "links",
                    "plnamespace": 0,
                    "pllimit": 200,
                    "format": "json",
                },
                headers=headers,
            )
            if links_resp.status_code == 200:
                pages = links_resp.json().get("query", {}).get("pages", {})
                raw_titles: List[str] = []
                for p in pages.values():
                    for lk in p.get("links", []):
                        t = (lk.get("title") or "").strip()
                        t_low = t.lower()
                        if not t or len(t) < 5 or len(t) > 42 or "(" in t:
                            continue
                        if t_low in topic_low or topic_low in t_low or t_low in seen_low:
                            continue
                        if any(sw in t_low for sw in skip_words):
                            continue
                        if any(ch.isdigit() for ch in t):
                            continue
                        raw_titles.append(t)
                step = max(1, len(raw_titles) // max(1, limit))
                for t in raw_titles[::step]:
                    t_low = t.lower()
                    if t_low not in seen_low:
                        seen_low.add(t_low)
                        found.append(t)
                    if len(found) >= limit:
                        break
        _WIKI_CACHE.set(key, found)
        return found
    except Exception as e:
        logger.debug(f"Wikipedia links skipped for '{topic}': {e}")
        return []


async def search_europepmc(query: str, limit: int = 10, max_year: Optional[int] = None) -> List[Paper]:
    """Query Europe PMC (generous rate limits, full abstracts, citation counts)."""
    client = get_http_client()
    q = f"({query})"
    if max_year:
        q = f"({query}) AND (FIRST_PDATE:[1900-01-01 TO {int(max_year)}-12-31])"
    try:
        resp = await client.get(
            "https://www.ebi.ac.uk/europepmc/webservices/rest/search",
            params={
                "query": q,
                "format": "json",
                "resultType": "core",
                "pageSize": limit,
            },
        )
        if resp.status_code != 200:
            return []
        items = resp.json().get("resultList", {}).get("result", []) or []
        papers: List[Paper] = []
        for item in items:
            title = _strip_html(item.get("title") or "")
            if not title:
                continue
            abstract = _strip_html(item.get("abstractText") or "")
            # Few papers had abstracts decades ago, so time-travel searches accept titles alone
            if not abstract and not max_year:
                continue
            year_raw = item.get("pubYear")
            year = int(year_raw) if year_raw and str(year_raw).isdigit() else None
            if max_year and year and year > max_year:
                continue
            author_str = item.get("authorString") or ""
            authors = [Author(name=a.strip()) for a in author_str.split(",") if a.strip()][:8]
            doi = item.get("doi")
            pmid = item.get("id") or ""
            url = f"https://doi.org/{doi}" if doi else f"https://europepmc.org/article/MED/{pmid}"
            kws = [k for k in (item.get("keywordList", {}).get("keyword") or []) if isinstance(k, str)][:8]
            papers.append(
                Paper(
                    id=f"openalex:epmc_{pmid}",  # Keep schema Literal compatible
                    provider_id=f"epmc_{pmid}",
                    title=title,
                    abstract=abstract,
                    authors=authors,
                    journal=(item.get("journalInfo", {}).get("journal", {}).get("title") or "Europe PMC"),
                    year=year,
                    doi=doi,
                    url=url,
                    pdf_url=None,
                    citation_count=int(item.get("citedByCount") or 0),
                    keywords=kws,
                    source="openalex",
                )
            )
        return papers
    except Exception as e:
        logger.debug(f"Europe PMC query failed for '{query}': {e}")
        return []


async def search_arxiv_safe(query: str, limit: int = 8, max_year: Optional[int] = None) -> List[Paper]:
    """Direct polite arXiv Atom search with zero retry storms on 429."""
    if max_year and max_year < ARXIV_FIRST_YEAR:
        return []
    client = get_http_client()
    encoded = urllib.parse.quote(query)
    url = f"{settings.ARXIV_BASE_URL}/query?search_query=all:{encoded}&start=0&max_results={limit}"
    try:
        resp = await client.get(url)
        if resp.status_code != 200:
            return []
        root = ET.fromstring(resp.text)
        ns = {"atom": "http://www.w3.org/2005/Atom"}
        papers: List[Paper] = []
        for entry in root.findall("atom:entry", ns):
            title_el = entry.find("atom:title", ns)
            sum_el = entry.find("atom:summary", ns)
            id_el = entry.find("atom:id", ns)
            pub_el = entry.find("atom:published", ns)
            title = (title_el.text or "").replace("\n", " ").strip() if title_el is not None else ""
            abstract = (sum_el.text or "").replace("\n", " ").strip() if sum_el is not None else ""
            raw_id = (id_el.text or "").strip() if id_el is not None else ""
            if not title or not abstract:
                continue
            year = None
            if pub_el is not None and pub_el.text and len(pub_el.text) >= 4 and pub_el.text[:4].isdigit():
                year = int(pub_el.text[:4])
            if max_year and year and year > max_year:
                continue
            clean_id = raw_id.split("/abs/")[-1] if "/abs/" in raw_id else raw_id
            authors = []
            for a_el in entry.findall("atom:author", ns)[:8]:
                n_el = a_el.find("atom:name", ns)
                if n_el is not None and n_el.text:
                    authors.append(Author(name=n_el.text.strip()))
            cat_el = entry.find("atom:category", ns)
            kws = [cat_el.get("term")] if (cat_el is not None and cat_el.get("term")) else []
            pdf_url = None
            for lk in entry.findall("atom:link", ns):
                if lk.get("title") == "pdf":
                    pdf_url = lk.get("href")
                    break
            papers.append(
                Paper(
                    id=f"arxiv:{clean_id}",
                    provider_id=clean_id,
                    title=title,
                    abstract=abstract,
                    authors=authors,
                    journal="arXiv",
                    year=year,
                    url=raw_id or f"https://arxiv.org/abs/{clean_id}",
                    pdf_url=pdf_url,
                    citation_count=0,
                    keywords=kws,
                    source="arxiv",
                )
            )
        return papers
    except Exception as e:
        logger.debug(f"arXiv search skipped for '{query}': {e}")
        return []


async def search_openalex_safe(
    query: str,
    limit: int = 10,
    max_year: Optional[int] = None,
) -> Tuple[List[Paper], Optional[int]]:
    """Query OpenAlex once (no retry storm). Returns (papers, total_count_or_None)."""
    client = get_http_client()
    params: Dict[str, Any] = {
        "search": query,
        "per-page": limit,
        "mailto": settings.OPENALEX_EMAIL,
    }
    if max_year:
        params["filter"] = f"publication_year:<{int(max_year) + 1}"
    try:
        resp = await client.get(f"{settings.OPENALEX_BASE_URL}/works", params=params)
        if resp.status_code != 200:
            return [], None
        data = resp.json()
        total = int(data.get("meta", {}).get("count", 0))
        papers: List[Paper] = []
        for item in data.get("results", []):
            try:
                papers.append(_oa_provider._normalize(item))
            except Exception:
                continue
        return papers, total
    except Exception as e:
        logger.debug(f"OpenAlex safe search skipped for '{query}': {e}")
        return [], None


def _is_court_case(title: str) -> bool:
    """Crossref also indexes law reports, such as "Smith v. Acme Ltd"."""
    return bool(re.search(r"\bv\.?\s", title, re.IGNORECASE) and re.search(r"\b(?:co\.|ltd|inc\b|corp)", title, re.IGNORECASE))


async def search_crossref_safe(query: str, limit: int = 12, max_year: Optional[int] = None) -> List[Paper]:
    """Crossref works with a known year; modern ones must also have an abstract."""
    filters = ["type:journal-article", f"until-pub-date:{int(max_year)}" if max_year else "has-abstract:true"]
    try:
        async with _crossref_slots:
            for attempt in range(2):
                resp = await get_http_client().get(
                    f"{settings.CROSSREF_BASE_URL}/works",
                    params={
                        "query.bibliographic": query,
                        "filter": ",".join(filters),
                        "rows": limit,
                        "select": "DOI,title,abstract,author,issued,container-title,is-referenced-by-count",
                        "mailto": settings.CROSSREF_MAILTO,
                    },
                )
                if resp.status_code != 429 or attempt:
                    break
                # Wait while holding the slot, or the next request runs into the same refusal
                await asyncio.sleep(CROSSREF_PAUSE_SECONDS)
        if resp.status_code != 200:
            return []
        papers: List[Paper] = []
        for item in resp.json().get("message", {}).get("items", []):
            title = _strip_html((item.get("title") or [""])[0])
            year = ((item.get("issued") or {}).get("date-parts") or [[None]])[0][0]
            doi = item.get("DOI")
            if not title or not year or not doi or (max_year and year > max_year) or _is_court_case(title):
                continue
            names = [f"{a.get('given', '')} {a.get('family', '')}".strip() for a in item.get("author") or []]
            papers.append(
                Paper(
                    id=f"crossref:{doi}",
                    provider_id=doi,
                    title=title,
                    abstract=_strip_html(item.get("abstract") or ""),
                    authors=[Author(name=n) for n in names if n][:8],
                    journal=(item.get("container-title") or ["Crossref"])[0],
                    year=year,
                    doi=doi,
                    url=f"https://doi.org/{doi}",
                    citation_count=int(item.get("is-referenced-by-count") or 0),
                    source="crossref",
                )
            )
        return papers
    except Exception as e:
        logger.debug(f"Crossref search skipped for '{query}': {e}")
        return []


async def guided_multi_source_search(
    query: str,
    limit: int = 12,
    max_year: Optional[int] = None,
    prefer_epmc: bool = True,
    use_crossref: bool = True,
) -> Tuple[List[Paper], Optional[int], Dict[str, int]]:
    """
    Resilient multi-source paper search across Europe PMC, arXiv, OpenAlex and Crossref.
    Returns (ranked_papers, openalex_total_or_None, source_counts_dict).
    Never invents fake counts on HTTP 429!
    """
    key = f"{query.lower().strip()}|lim={limit}|y={max_year or 'all'}|crossref={use_crossref}"
    cached = _GUIDED_CACHE.get(key)
    if cached is not None:
        return cached

    tasks = [
        search_europepmc(query, limit=limit, max_year=max_year) if prefer_epmc else asyncio.sleep(0, result=[]),
        search_arxiv_safe(query, limit=min(10, limit), max_year=max_year),
        search_openalex_safe(query, limit=limit, max_year=max_year),
    ]
    if max_year and use_crossref:
        tasks.append(search_crossref_safe(query, limit=limit, max_year=max_year))
    epmc_res, arxiv_res, oa_res, *crossref_res = await asyncio.gather(
        *(asyncio.wait_for(t, _SLOWEST_SOURCE_SECONDS) for t in tasks), return_exceptions=True
    )

    epmc_papers = epmc_res if isinstance(epmc_res, list) else []
    arxiv_papers = arxiv_res if isinstance(arxiv_res, list) else []
    if isinstance(oa_res, tuple):
        oa_papers, oa_total = oa_res
    else:
        oa_papers, oa_total = [], None
    crossref_papers = crossref_res[0] if crossref_res and isinstance(crossref_res[0], list) else []
    if not max_year and use_crossref and oa_total is None:
        crossref_papers = await search_crossref_safe(query, limit=limit)

    source_counts = {
        "europepmc": len(epmc_papers),
        "arxiv": len(arxiv_papers),
        "openalex": len(oa_papers),
        "crossref": len(crossref_papers),
    }

    combined = oa_papers + epmc_papers + crossref_papers + arxiv_papers
    deduped = Deduplicator.deduplicate(combined)
    # Prefer papers with real abstracts, except in the past, where few have one
    with_abs = [p for p in deduped if p.abstract and len(p.abstract) > 60]
    pool = with_abs if not max_year and len(with_abs) >= min(4, len(deduped)) else deduped
    ranked = RankingEngine.rank(pool, query)[:limit]

    result = (ranked, oa_total, source_counts)
    if ranked:
        _GUIDED_CACHE.set(key, result)
    return result
