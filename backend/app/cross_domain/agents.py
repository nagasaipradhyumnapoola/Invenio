"""
Specialized Multi-Agent Architecture for Cross-Domain Research Discovery.

Zero heavy C-extension dependencies (pure Python TF-IDF, cosine similarity,
and spherical k-means via text_math.py) so Vercel Serverless deploys stay small.

Agents:
  1. DomainScoutAgent          — Profiles Domain A + atlas candidates + Open-World Swanson ABC bridges
  2. MultiDomainResearchAgent  — Parallel cached fetch of A, B, A∩B + OpenAlex counts & year trend + max_year time-travel
  3. AnalogyCorrelationAgent   — Domain distance, mechanism signatures, domain-filtered TF-IDF, bibliographic coupling, named clusters & bipartite KG
  4. EvidenceNoveltyAgent      — Real abstract claim extraction, A-limitation ↔ B-method matching, polarity contradiction detection
  5. HypothesisSynthesisAgent  — Transparent opportunity scoring, maturity staging, falsifiable hypotheses & protocols
  6. SkepticCriticAgent        — Rosetta Stone mapping + Skeptic verdict (in critic.py, optional Gemini/OpenAI upgrade)
"""

import asyncio
import logging
import math
import re
import uuid
from collections import Counter
from typing import Any, Dict, List, Optional, Tuple

from app.core.config import settings
from app.core.http_client import SourcePaused, get_http_client
from app.correlation.models import Evidence, GraphEdge, GraphNode, ResearchGap
from app.cross_domain.mechanisms import (
    DOMAIN_ATLAS,
    MECHANISMS,
    infer_domain_group,
    score_text_mechanisms,
)
from app.cross_domain.models import (
    CandidateDomainScore,
    CrossDomainBridge,
    CrossDomainOpportunity,
    DomainSignature,
    ExtractedClaim,
    LimitationMethodPair,
    MechanismMatch,
    NamedCluster,
    RealContradiction,
    SharedCitation,
    SwansonBridge,
    YearTrendPoint,
)
from app.cross_domain.text_math import (
    TTLCache,
    compute_tfidf_vectors,
    shared_top_terms,
    simple_cluster_docs,
    sparse_cosine,
    top_terms_from_vectors,
)
from app.research.deduplicator import Deduplicator
from app.research.models import Paper
from app.research.normalizer import Normalizer
from app.research.providers.openalex import OpenAlexProvider
from app.research.ranking import RankingEngine
from app.research.registry import ProviderRegistry

logger = logging.getLogger(__name__)

# Process-local TTL caches to slash latency and avoid rate limits
_COUNT_CACHE = TTLCache(ttl_seconds=1800, max_size=512)
_TREND_CACHE = TTLCache(ttl_seconds=1800, max_size=256)
_CORPUS_CACHE = TTLCache(ttl_seconds=900, max_size=128)
_SWANSON_CACHE = TTLCache(ttl_seconds=1800, max_size=128)

_STOP_CONCEPTS = {
    "computer science", "science", "medicine", "biology", "physics", "engineering",
    "mathematics", "chemistry", "psychology", "art", "business", "economics",
    "sociology", "political science", "geography", "history", "philosophy",
    "materials science", "environmental science", "geology", "review",
    "humanities", "research", "study", "analysis", "system", "model", "method",
    "approach", "algorithm", "framework", "application", "applications", "data",
    "field", "process", "result", "results", "paper", "journal", "article",
    "artificial intelligence", "deep learning", "big data", "matlab",
}


def _extract_sentences(text: str) -> List[str]:
    if not text:
        return []
    parts = re.split(r"(?<=[.!?])\s+", text.strip())
    return [s.strip() for s in parts if 6 <= len(s.split()) <= 55]


def _best_excerpt(text: str, terms: List[str], fallback_len: int = 220) -> str:
    if not text:
        return ""
    sentences = _extract_sentences(text)
    if not sentences:
        return text[:fallback_len].strip()
    if not terms:
        return sentences[0][:fallback_len].strip()
    best_s = max(
        sentences,
        key=lambda s: sum(1 for t in terms if t.lower() in s.lower()),
    )
    return best_s[:280].strip()


def format_joint_count(count: Optional[int]) -> str:
    """Describe how many papers join two fields, admitting when the count is unknown."""
    return "joint paper count unverified" if count is None else f"{count:,} joint papers"


def _domain_stop_words(domain_a: str, domain_b: str) -> set[str]:
    words = set()
    for d in (domain_a, domain_b):
        for w in re.findall(r"[a-zA-Z]{3,}", d.lower()):
            words.add(w)
    return words


# Used in score formulas when novelty is unknown: neither rewards nor punishes.
NEUTRAL_NOVELTY = 0.5


def _compute_white_space_novelty(intersection_count: Optional[int]) -> Tuple[Optional[float], str]:
    """Return (novelty, maturity stage); (None, "unverified") when the count is unknown."""
    if intersection_count is None:
        return None, "unverified"
    if intersection_count <= 0:
        return 1.0, "white-space"
    novelty = max(0.05, min(1.0, 1.0 - (math.log10(intersection_count + 1) / 6.2)))
    if intersection_count < 150:
        stage = "white-space"
    elif intersection_count < 3000:
        stage = "emerging"
    elif intersection_count < 50000:
        stage = "active"
    else:
        stage = "saturated"
    return round(novelty, 4), stage


async def _openalex_get(params: Dict[str, Any], retries: int = 1) -> Optional[Dict[str, Any]]:
    """Polite OpenAlex GET helper with brief retry on HTTP 429."""
    client = get_http_client()
    url = f"{settings.OPENALEX_BASE_URL}/works"
    for attempt in range(retries + 1):
        try:
            resp = await client.get(url, params=params)
            if resp.status_code == 200:
                return resp.json()
            if resp.status_code == 429 and attempt < retries:
                await asyncio.sleep(0.9 * (attempt + 1))
                continue
            return None
        except Exception as e:
            if attempt < retries:
                await asyncio.sleep(0.5)
                continue
            logger.warning(f"OpenAlex request failed: {e}")
            return None
    return None


async def fetch_openalex_count(query: str, max_year: Optional[int] = None) -> Optional[int]:
    """Return the number of matching OpenAlex works, or None if OpenAlex did not answer."""
    key = f"{query.lower().strip()}|y={max_year or 'all'}"
    cached = _COUNT_CACHE.get(key)
    if cached is not None:
        return cached
    params: Dict[str, Any] = {
        "search": query,
        "per-page": 1,
        "mailto": settings.OPENALEX_EMAIL,
    }
    if max_year:
        params["filter"] = f"publication_year:<{int(max_year) + 1}"
    data = await _openalex_get(params)
    if data is not None:
        count = int(data.get("meta", {}).get("count", 0))
        _COUNT_CACHE.set(key, count)
        return count
    return None


async def fetch_intersection_trend(query: str, max_year: Optional[int] = None) -> List[YearTrendPoint]:
    """Fetch publication-year histogram for A∩B from OpenAlex group_by=publication_year."""
    key = f"{query.lower().strip()}|y={max_year or 'all'}"
    cached = _TREND_CACHE.get(key)
    if cached is not None:
        return cached
    client = get_http_client()
    params: Dict[str, Any] = {
        "search": query,
        "group_by": "publication_year",
        "mailto": settings.OPENALEX_EMAIL,
    }
    if max_year:
        params["filter"] = f"publication_year:<{int(max_year) + 1}"
    try:
        resp = await client.get(f"{settings.OPENALEX_BASE_URL}/works", params=params)
        if resp.status_code == 200:
            groups = resp.json().get("group_by") or []
            points: List[YearTrendPoint] = []
            for g in groups:
                try:
                    yr = int(g.get("key"))
                    cnt = int(g.get("count", 0))
                except (TypeError, ValueError):
                    continue
                if yr < 1990:
                    continue
                if max_year and yr > max_year:
                    continue
                points.append(YearTrendPoint(year=yr, count=cnt))
            points.sort(key=lambda p: p.year)
            # Keep last 20 years for clean sparkline visualization
            trimmed = points[-20:]
            _TREND_CACHE.set(key, trimmed)
            return trimmed
    except SourcePaused:
        pass  # already known and shown as a warning
    except Exception as e:
        logger.warning(f"OpenAlex trend lookup failed for '{query}': {e}")
    return []


async def find_shared_citations(
    papers_a: List[Paper],
    papers_b: List[Paper],
    max_results: int = 8,
) -> List[SharedCitation]:
    """
    Bibliographic coupling via OpenAlex referenced_works.
    Finds foundational papers cited by BOTH Domain A and Domain B.
    """
    refs_a: Dict[str, List[str]] = {}
    refs_b: Dict[str, List[str]] = {}

    for p in papers_a:
        for rw in p.referenced_works:
            refs_a.setdefault(rw, []).append(p.id)
    for p in papers_b:
        for rw in p.referenced_works:
            refs_b.setdefault(rw, []).append(p.id)

    overlap_ids = set(refs_a.keys()) & set(refs_b.keys())
    if not overlap_ids:
        return []

    ranked_ids = sorted(
        overlap_ids,
        key=lambda wid: len(refs_a[wid]) + len(refs_b[wid]),
        reverse=True,
    )[:max_results]

    # Batch-resolve OpenAlex IDs in a single polite HTTP call
    client = get_http_client()
    resolved: Dict[str, Dict[str, Any]] = {}
    try:
        filter_str = "openalex:" + "|".join(ranked_ids)
        resp = await client.get(
            f"{settings.OPENALEX_BASE_URL}/works",
            params={
                "filter": filter_str,
                "per-page": len(ranked_ids),
                "select": "id,title,publication_year,cited_by_count,doi",
                "mailto": settings.OPENALEX_EMAIL,
            },
        )
        if resp.status_code == 200:
            for item in resp.json().get("results", []):
                wid = (item.get("id") or "").replace("https://openalex.org/", "")
                if wid:
                    resolved[wid] = item
    except Exception as e:
        logger.warning(f"Shared citation batch lookup failed: {e}")

    out: List[SharedCitation] = []
    for wid in ranked_ids:
        meta = resolved.get(wid, {})
        doi = meta.get("doi")
        out.append(
            SharedCitation(
                work_id=wid,
                title=meta.get("title") or f"OpenAlex Work {wid}",
                year=meta.get("publication_year"),
                citation_count=int(meta.get("cited_by_count") or 0),
                url=doi or f"https://openalex.org/{wid}",
                cited_by_a=list(dict.fromkeys(refs_a[wid]))[:5],
                cited_by_b=list(dict.fromkeys(refs_b[wid]))[:5],
            )
        )
    return out


def build_domain_signature(domain: str, papers: List[Paper], total_count: Optional[int] = None) -> DomainSignature:
    concept_counter: Counter[str] = Counter()
    field_counter: Counter[str] = Counter()
    mech_totals: Dict[str, float] = {m: 0.0 for m in MECHANISMS}
    mech_docs: Dict[str, int] = {m: 0 for m in MECHANISMS}

    for p in papers:
        if p.primary_field:
            field_counter[p.primary_field] += 1
        for kw in p.keywords:
            k_low = kw.lower().strip()
            if not k_low or k_low.startswith("cs.") or k_low.startswith("q-bio."):
                continue
            if k_low in _STOP_CONCEPTS:
                field_counter[kw.strip()] += 1
            else:
                concept_counter[kw.strip()] += 1

        p_scores, _ = score_text_mechanisms(f"{p.title} {p.abstract}")
        for m_id, s in p_scores.items():
            mech_totals[m_id] += s
            mech_docs[m_id] += 1

    n = max(1, len(papers))
    norm_mechs: Dict[str, float] = {}
    for m_id, tot in mech_totals.items():
        if tot > 0:
            prevalence = mech_docs[m_id] / n
            intensity = tot / max(1, mech_docs[m_id])
            norm_mechs[m_id] = round(min(1.0, (0.65 * prevalence + 0.35 * intensity)), 4)

    top_mechs = [
        MECHANISMS[m_id]["label"]
        for m_id, _ in sorted(norm_mechs.items(), key=lambda x: x[1], reverse=True)[:5]
    ]

    docs = [f"{p.title} {p.abstract}" for p in papers if p.title or p.abstract]
    vectors = compute_tfidf_vectors(docs, use_bigrams=True, max_features=400)
    top_keywords = [
        t for t in top_terms_from_vectors(vectors, top_k=14)
        if t not in _STOP_CONCEPTS and len(t) > 3
    ][:10]

    return DomainSignature(
        domain=domain,
        paper_count=len(papers),
        total_available_count=total_count,
        top_concepts=[c for c, _ in concept_counter.most_common(12)],
        top_keywords=top_keywords,
        top_fields=[f for f, _ in field_counter.most_common(6)],
        mechanism_scores=norm_mechs,
        top_mechanisms=top_mechs,
    )


class DomainScoutAgent:
    """
    Agent 1: Profiles Domain A, ranks distant candidates from the atlas,
    AND performs open-world Swanson ABC discovery across ANY OpenAlex field!
    """

    def __init__(self, registry: Optional[ProviderRegistry] = None):
        self.registry = registry or ProviderRegistry()

    async def discover_swanson_bridges(
        self,
        domain_a: str,
        sig_a: DomainSignature,
        max_year: Optional[int] = None,
        limit: int = 6,
    ) -> List[SwansonBridge]:
        """
        Open-world Swanson ABC pivot:
        Takes Domain A's distinctive intermediate mechanism/B-terms and finds
        high-impact papers in DIFFERENT OpenAlex scholarly fields using the same B-term.
        """
        key = f"{domain_a.lower()}|y={max_year or 'all'}|{','.join(sig_a.top_keywords[:3])}"
        cached = _SWANSON_CACHE.get(key)
        if cached is not None:
            return cached

        # Pick 2 strong B-terms from Domain A's extracted mechanisms (not raw domain name)
        a_tokens = set(re.findall(r"[a-zA-Z]{3,}", domain_a.lower()))
        b_terms: List[str] = []
        top_mech_ids = [
            m_id for m_id, _ in sorted(sig_a.mechanism_scores.items(), key=lambda x: x[1], reverse=True)[:3]
        ]
        for mid in top_mech_ids:
            # Use a representative multi-word or distinctive term from the mechanism
            for term in MECHANISMS[mid]["terms"]:
                if len(term) >= 7 and not any(t in term for t in a_tokens):
                    b_terms.append(term)
                    break
        if not b_terms:
            b_terms = [k for k in sig_a.top_keywords if not any(t in k for t in a_tokens)][:2]
        if not b_terms:
            return []

        fields_a = {f.lower() for f in sig_a.top_fields}
        client = get_http_client()
        bridges: List[SwansonBridge] = []
        seen_fields = set()

        async def _query_b(b_term: str) -> List[SwansonBridge]:
            params: Dict[str, Any] = {
                "search": b_term,
                "per-page": 15,
                "sort": "cited_by_count:desc",
                "mailto": settings.OPENALEX_EMAIL,
            }
            if max_year:
                params["filter"] = f"publication_year:<{int(max_year) + 1}"
            found: List[SwansonBridge] = []
            try:
                resp = await client.get(f"{settings.OPENALEX_BASE_URL}/works", params=params)
                if resp.status_code != 200:
                    return []
                for item in resp.json().get("results", []):
                    title = item.get("title") or ""
                    if not title:
                        continue
                    pt = item.get("primary_topic") or {}
                    field_name = (pt.get("field") or {}).get("display_name") or ""
                    if not field_name:
                        concepts = item.get("concepts") or []
                        field_name = concepts[0].get("display_name", "") if concepts else ""
                    if not field_name or field_name.lower() in fields_a or field_name.lower() in seen_fields:
                        continue
                    # Ensure target paper isn't already explicitly Domain A
                    title_low = title.lower()
                    if any(t in title_low for t in a_tokens if len(t) > 4):
                        continue
                    seen_fields.add(field_name.lower())
                    subfield = (pt.get("subfield") or {}).get("display_name") or field_name
                    found.append(
                        SwansonBridge(
                            b_term=b_term,
                            target_field=subfield,
                            target_paper_title=title,
                            target_paper_url=item.get("doi") or item.get("id") or "",
                            target_paper_year=item.get("publication_year"),
                            rationale=(
                                f"Swanson ABC pivot: '{domain_a}' uses '{b_term}', which independently "
                                f"anchors '{subfield}' (outside Domain A's primary field)."
                            ),
                        )
                    )
                    if len(found) >= 3:
                        break
            except SourcePaused:
                pass  # already known and shown as a warning
            except Exception as e:
                logger.warning(f"Swanson pivot failed for '{b_term}': {e}")
            return found

        results = await asyncio.gather(*[_query_b(bt) for bt in b_terms[:2]], return_exceptions=True)
        for res in results:
            if isinstance(res, list):
                bridges.extend(res)

        out = bridges[:limit]
        _SWANSON_CACHE.set(key, out)
        return out

    async def discover_candidates(
        self,
        domain_a: str,
        papers_a: List[Paper],
        top_k: int = 5,
        max_year: Optional[int] = None,
        skip_counts: bool = False,
    ) -> Tuple[DomainSignature, List[CandidateDomainScore], List[SwansonBridge]]:
        sig_a = build_domain_signature(domain_a, papers_a)
        group_a = infer_domain_group(domain_a)
        mechs_a = sig_a.mechanism_scores
        a_lower = domain_a.lower()

        scored: List[CandidateDomainScore] = []
        for entry in DOMAIN_ATLAS:
            cand_name = entry["domain"]
            cand_low = cand_name.lower()
            if cand_low in a_lower or a_lower in cand_low:
                continue
            cand_tokens = set(cand_low.split())
            a_tokens = set(a_lower.split())
            if cand_tokens and a_tokens and len(cand_tokens & a_tokens) / max(1, len(cand_tokens | a_tokens)) > 0.4:
                continue

            cand_mechs = set(entry["mechanisms"])
            if mechs_a:
                shared_ids = [m for m in cand_mechs if mechs_a.get(m, 0) > 0.05]
                analogy_raw = sum(mechs_a.get(m, 0) for m in shared_ids) / max(1.0, min(len(cand_mechs), 4))
                analogy_preview = round(min(1.0, analogy_raw), 4)
            else:
                a_entry = next((e for e in DOMAIN_ATLAS if e["domain"] in a_lower or a_lower in e["domain"]), None)
                base_mechs = set(a_entry["mechanisms"]) if a_entry else {"network_topology", "feedback_homeostasis"}
                shared_ids = list(cand_mechs & base_mechs)
                analogy_preview = round(len(shared_ids) / max(1, len(cand_mechs | base_mechs)), 4)

            if not shared_ids:
                continue

            same_group = entry["group"] == group_a and group_a != "general"
            distance_est = 0.35 if same_group else 0.90
            shared_labels = [
                MECHANISMS[m]["label"]
                for m in sorted(shared_ids, key=lambda x: mechs_a.get(x, 0), reverse=True)[:4]
            ]
            prelim_score = round(0.55 * analogy_preview + 0.45 * distance_est, 4)
            scored.append(
                CandidateDomainScore(
                    domain=cand_name,
                    discipline_group=entry["group"],
                    distance_estimate=distance_est,
                    shared_mechanisms=shared_labels,
                    analogy_preview=analogy_preview,
                    discovery_score=prelim_score,
                )
            )

        scored.sort(key=lambda c: c.discovery_score, reverse=True)
        top_candidates = scored[:top_k]

        # Fetch intersection counts (skipped in pair mode to stay gentle on OpenAlex rate limits) + Swanson ABC bridges
        if skip_counts:
            swanson_bridges = await self.discover_swanson_bridges(domain_a, sig_a, max_year=max_year)
            return sig_a, top_candidates, swanson_bridges

        count_tasks = [fetch_openalex_count(f"{domain_a} {c.domain}", max_year=max_year) for c in top_candidates]
        swanson_task = self.discover_swanson_bridges(domain_a, sig_a, max_year=max_year)
        all_results = await asyncio.gather(*count_tasks, swanson_task, return_exceptions=True)

        counts = all_results[:-1]
        swanson_bridges = all_results[-1] if isinstance(all_results[-1], list) else []

        for cand, cnt in zip(top_candidates, counts):
            real_cnt = cnt if isinstance(cnt, int) else None
            cand.existing_intersection_count = real_cnt
            novelty, _ = _compute_white_space_novelty(real_cnt)
            cand.discovery_score = round(
                0.40 * cand.analogy_preview + 0.30 * cand.distance_estimate + 0.30 * (NEUTRAL_NOVELTY if novelty is None else novelty),
                4,
            )

        top_candidates.sort(key=lambda c: c.discovery_score, reverse=True)
        return sig_a, top_candidates, swanson_bridges


class MultiDomainResearchAgent:
    """
    Agent 2: Fetches Corpus A, Corpus B, and intersection A∩B in parallel
    with TTL caching, OpenAlex hit counts, year trend curve, and optional max_year time-travel!
    """

    def __init__(self):
        self.registry = ProviderRegistry()
        self.normalizer = Normalizer()
        self.deduplicator = Deduplicator()
        self.ranking = RankingEngine()
        self.oa_provider = OpenAlexProvider()

    async def _fetch_openalex_with_year(self, query: str, limit: int, max_year: Optional[int]) -> List[Paper]:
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
                return []
            papers = []
            for item in resp.json().get("results", []):
                try:
                    papers.append(self.oa_provider._normalize(item))
                except Exception:
                    continue
            return papers
        except Exception as e:
            logger.warning(f"OpenAlex fetch failed for '{query}': {e}")
            return []

    async def fetch_corpus(self, query: str, limit: int = 16, max_year: Optional[int] = None) -> List[Paper]:
        cache_key = f"{query.lower().strip()}|lim={limit}|y={max_year or 'all'}"
        cached = _CORPUS_CACHE.get(cache_key)
        if cached is not None:
            return cached

        if max_year:
            # Time-Travel mode: query OpenAlex with strict publication_year <= max_year
            raw = await self._fetch_openalex_with_year(query, max(12, limit), max_year)
        else:
            raw = await self.registry.search_all(query=query, limit_per_provider=max(10, limit))

        normalized = self.normalizer.normalize_list(raw)
        if max_year:
            normalized = [p for p in normalized if p.year is None or p.year <= max_year]
        unique = self.deduplicator.deduplicate(normalized)
        ranked = self.ranking.rank(unique, query)[:limit]
        if ranked:
            _CORPUS_CACHE.set(cache_key, ranked)
        return ranked

    async def fetch_pair(
        self,
        domain_a: str,
        domain_b: str,
        limit_per_domain: int = 16,
        intersection_limit: int = 10,
        pre_fetched_a: Optional[List[Paper]] = None,
        max_year: Optional[int] = None,
    ) -> Tuple[List[Paper], List[Paper], List[Paper], Optional[int], Optional[int], Optional[int], List[YearTrendPoint]]:
        tasks = [
            self._identity(pre_fetched_a)
            if pre_fetched_a is not None
            else self.fetch_corpus(domain_a, limit_per_domain, max_year=max_year),
            self.fetch_corpus(domain_b, limit_per_domain, max_year=max_year),
            self.fetch_corpus(f"{domain_a} {domain_b}", intersection_limit, max_year=max_year),
            fetch_openalex_count(domain_a, max_year=max_year),
            fetch_openalex_count(domain_b, max_year=max_year),
            fetch_openalex_count(f"{domain_a} {domain_b}", max_year=max_year),
            fetch_intersection_trend(f"{domain_a} {domain_b}", max_year=max_year),
        ]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        papers_a = results[0] if isinstance(results[0], list) else []
        papers_b = results[1] if isinstance(results[1], list) else []
        inter_papers = results[2] if isinstance(results[2], list) else []
        count_a = results[3] if isinstance(results[3], int) else None
        count_b = results[4] if isinstance(results[4], int) else None
        count_inter = results[5] if isinstance(results[5], int) else None
        trend = results[6] if isinstance(results[6], list) else []

        ids_a = {p.id for p in papers_a}
        titles_a = {p.title.lower().strip() for p in papers_a}
        clean_b = [p for p in papers_b if p.id not in ids_a and p.title.lower().strip() not in titles_a]

        return papers_a, clean_b, inter_papers, count_a, count_b, count_inter, trend

    @staticmethod
    async def _identity(items: List[Paper]) -> List[Paper]:
        return items


class AnalogyCorrelationAgent:
    """
    Agent 3: Pure-Python domain distance, mechanism signatures, domain-filtered
    TF-IDF semantic analogy, named topic clusters, and bipartite KG.
    """

    def analyze(
        self,
        domain_a: str,
        domain_b: str,
        papers_a: List[Paper],
        papers_b: List[Paper],
        count_a: Optional[int],
        count_b: Optional[int],
        count_inter: Optional[int],
        shared_citations_count: int = 0,
    ) -> Dict[str, Any]:
        sig_a = build_domain_signature(domain_a, papers_a, count_a)
        sig_b = build_domain_signature(domain_b, papers_b, count_b)

        concepts_a = {c.lower() for c in sig_a.top_concepts}
        concepts_b = {c.lower() for c in sig_b.top_concepts}
        c_jaccard = len(concepts_a & concepts_b) / max(1, len(concepts_a | concepts_b)) if (concepts_a or concepts_b) else 0.0

        fields_a = {f.lower() for f in sig_a.top_fields}
        fields_b = {f.lower() for f in sig_b.top_fields}
        f_jaccard = len(fields_a & fields_b) / max(1, len(fields_a | fields_b)) if (fields_a or fields_b) else 0.0

        group_a = infer_domain_group(domain_a)
        group_b = infer_domain_group(domain_b)
        group_bonus = 0.15 if (group_a != group_b and group_a != "general" and group_b != "general") else 0.0
        domain_distance = round(min(1.0, max(0.05, 1.0 - (0.65 * c_jaccard + 0.35 * f_jaccard) + group_bonus)), 4)

        paper_mechs_a = {p.id: score_text_mechanisms(f"{p.title} {p.abstract}") for p in papers_a}
        paper_mechs_b = {p.id: score_text_mechanisms(f"{p.title} {p.abstract}") for p in papers_b}

        mechanism_matches: List[MechanismMatch] = []
        for mech_id, meta in MECHANISMS.items():
            sa = sig_a.mechanism_scores.get(mech_id, 0.0)
            sb = sig_b.mechanism_scores.get(mech_id, 0.0)
            if sa > 0 and sb > 0:
                bridge_str = round(math.sqrt(sa * sb), 4)
                terms_a: set[str] = set()
                terms_b: set[str] = set()
                pids_a: List[str] = []
                pids_b: List[str] = []
                for p in papers_a:
                    sc, mt = paper_mechs_a[p.id]
                    if mech_id in sc:
                        pids_a.append(p.id)
                        terms_a.update(mt.get(mech_id, []))
                for p in papers_b:
                    sc, mt = paper_mechs_b[p.id]
                    if mech_id in sc:
                        pids_b.append(p.id)
                        terms_b.update(mt.get(mech_id, []))
                mechanism_matches.append(
                    MechanismMatch(
                        mechanism_id=mech_id,
                        label=meta["label"],
                        description=meta["description"],
                        domain_a_score=sa,
                        domain_b_score=sb,
                        bridge_strength=bridge_str,
                        matched_terms_a=sorted(terms_a)[:8],
                        matched_terms_b=sorted(terms_b)[:8],
                        paper_a_ids=pids_a[:8],
                        paper_b_ids=pids_b[:8],
                    )
                )

        mechanism_matches.sort(key=lambda m: m.bridge_strength, reverse=True)

        # Cosine similarity over the universal mechanism vector (pure Python)
        all_mids = list(MECHANISMS.keys())
        va = [sig_a.mechanism_scores.get(m, 0.0) for m in all_mids]
        vb = [sig_b.mechanism_scores.get(m, 0.0) for m in all_mids]
        na = math.sqrt(sum(x * x for x in va))
        nb = math.sqrt(sum(x * x for x in vb))
        mech_cosine = sum(x * y for x, y in zip(va, vb)) / (na * nb) if (na > 0 and nb > 0) else 0.0

        # Domain-filtered pure-Python TF-IDF similarity
        stop_terms = _domain_stop_words(domain_a, domain_b)
        docs_all = [f"{p.title} {p.abstract}" for p in papers_a] + [f"{p.title} {p.abstract}" for p in papers_b]
        vecs_all = compute_tfidf_vectors(docs_all, extra_stop=stop_terms, use_bigrams=True, max_features=1200)
        vecs_a = vecs_all[: len(papers_a)]
        vecs_b = vecs_all[len(papers_a) :]

        bridges: List[CrossDomainBridge] = []
        for i, pa in enumerate(papers_a):
            sa_map, ma_terms = paper_mechs_a[pa.id]
            for j, pb in enumerate(papers_b):
                sb_map, mb_terms = paper_mechs_b[pb.id]
                shared_mids = [m for m in sa_map if m in sb_map]
                sem_score = sparse_cosine(vecs_a[i], vecs_b[j]) if (i < len(vecs_a) and j < len(vecs_b)) else 0.0
                if not shared_mids and sem_score < 0.14:
                    continue

                mech_score = 0.0
                if shared_mids:
                    mech_score = min(
                        1.0,
                        sum(math.sqrt(sa_map[m] * sb_map[m]) for m in shared_mids) / max(1.5, len(shared_mids) * 0.7),
                    )
                combined = round(min(1.0, 0.65 * mech_score + 0.35 * min(1.0, sem_score * 2.5)), 4)
                if combined < 0.18:
                    continue

                shared_labels = [
                    MECHANISMS[m]["label"]
                    for m in sorted(shared_mids, key=lambda m: sa_map[m] * sb_map[m], reverse=True)[:3]
                ]
                terms_a = [t for m in shared_mids for t in ma_terms.get(m, [])][:4]
                terms_b = [t for m in shared_mids for t in mb_terms.get(m, [])][:4]
                explanation = (
                    f"Connects via {', '.join(shared_labels)} "
                    f"({domain_a}: {', '.join(terms_a) or 'structural context'} ↔ "
                    f"{domain_b}: {', '.join(terms_b) or 'structural context'})"
                    if shared_labels
                    else f"Domain-filtered abstract analogy (cosine {sem_score:.2f}) despite distinct field labels."
                )
                bridges.append(
                    CrossDomainBridge(
                        id=f"bridge_{uuid.uuid4().hex[:8]}",
                        source_paper_id=pa.id,
                        source_title=pa.title,
                        target_paper_id=pb.id,
                        target_title=pb.title,
                        shared_mechanisms=shared_labels,
                        mechanism_score=round(mech_score, 4),
                        semantic_score=round(sem_score, 4),
                        combined_score=combined,
                        explanation=explanation,
                        excerpt_a=_best_excerpt(pa.abstract or pa.title, terms_a),
                        excerpt_b=_best_excerpt(pb.abstract or pb.title, terms_b),
                    )
                )

        bridges.sort(key=lambda b: b.combined_score, reverse=True)
        top_bridges = bridges[:18]

        top_bridge_avg = sum(b.combined_score for b in top_bridges[:5]) / max(1, len(top_bridges[:5])) if top_bridges else 0.0
        citation_bonus = min(0.12, shared_citations_count * 0.03)
        analogy_score = round(min(1.0, 0.50 * mech_cosine + 0.42 * top_bridge_avg + citation_bonus), 4)

        white_space, maturity = _compute_white_space_novelty(count_inter)
        synergy = math.sqrt(max(0.0, domain_distance * analogy_score))
        novelty_for_score = NEUTRAL_NOVELTY if white_space is None else white_space
        opportunity_score = round(min(1.0, 0.60 * synergy + 0.40 * novelty_for_score * (0.4 + 0.6 * analogy_score)), 4)

        clusters = self._build_named_clusters(domain_a, papers_a, "A") + self._build_named_clusters(domain_b, papers_b, "B")
        graph_nodes, graph_edges = self._build_graph(
            domain_a, domain_b, papers_a, papers_b, mechanism_matches[:6], top_bridges[:10]
        )
        gaps = self._build_gaps(domain_a, domain_b, mechanism_matches, count_inter, maturity, domain_distance, analogy_score)

        return {
            "domain_a_signature": sig_a,
            "domain_b_signature": sig_b,
            "domain_distance": domain_distance,
            "analogy_score": analogy_score,
            "white_space_novelty": white_space,
            "opportunity_score": opportunity_score,
            "maturity_stage": maturity,
            "mechanism_matches": mechanism_matches,
            "bridges": top_bridges,
            "clusters": clusters,
            "graph_nodes": graph_nodes,
            "graph_edges": graph_edges,
            "gaps": gaps,
        }

    def _build_named_clusters(self, domain: str, papers: List[Paper], tag: str) -> List[NamedCluster]:
        if len(papers) < 3:
            return []
        vecs = compute_tfidf_vectors([f"{p.title} {p.abstract}" for p in papers], use_bigrams=True, max_features=300)
        k = min(3, max(2, len(papers) // 5))
        labels, cluster_terms = simple_cluster_docs(vecs, k=k)
        clusters: List[NamedCluster] = []
        for cid in range(k):
            pids = [papers[i].id for i, lbl in enumerate(labels) if lbl == cid]
            if not pids:
                continue
            terms = cluster_terms[cid]
            name = " / ".join(t.title() for t in terms[:2]) or f"{domain.title()} Cluster {cid + 1}"
            clusters.append(
                NamedCluster(id=f"cluster_{tag}_{cid}", name=name, domain=domain, top_terms=terms, paper_ids=pids)
            )
        return clusters

    def _build_graph(
        self,
        domain_a: str,
        domain_b: str,
        papers_a: List[Paper],
        papers_b: List[Paper],
        top_mechs: List[MechanismMatch],
        top_bridges: List[CrossDomainBridge],
    ) -> Tuple[List[GraphNode], List[GraphEdge]]:
        nodes: Dict[str, GraphNode] = {}
        edges: List[GraphEdge] = []

        dom_a_id = f"domain:{domain_a.lower()}"
        dom_b_id = f"domain:{domain_b.lower()}"
        nodes[dom_a_id] = GraphNode(id=dom_a_id, label=domain_a.title(), group="domain", properties={"side": "A", "paper_count": len(papers_a)})
        nodes[dom_b_id] = GraphNode(id=dom_b_id, label=domain_b.title(), group="domain", properties={"side": "B", "paper_count": len(papers_b)})

        paper_map_a = {p.id: p for p in papers_a}
        paper_map_b = {p.id: p for p in papers_b}
        used_a = list(dict.fromkeys([b.source_paper_id for b in top_bridges] + [p.id for p in papers_a[:4]]))[:7]
        used_b = list(dict.fromkeys([b.target_paper_id for b in top_bridges] + [p.id for p in papers_b[:4]]))[:7]

        for pid in used_a:
            p = paper_map_a.get(pid)
            if not p:
                continue
            nodes[pid] = GraphNode(
                id=pid, label=p.title, group="paper",
                properties={"side": "A", "domain": domain_a, "year": p.year, "citations": p.citation_count, "source": p.source, "authors": [a.name for a in p.authors], "keywords": p.keywords[:6]},
            )
            edges.append(GraphEdge(id=f"edge_domA_{pid}", source=dom_a_id, target=pid, relationship="has_topic", weight=0.45, evidence=[Evidence(id=f"ev_domA_{pid}", description=f"Paper from {domain_a} corpus.", confidence=0.95, supporting_paper_ids=[pid])]))

        for pid in used_b:
            p = paper_map_b.get(pid)
            if not p:
                continue
            nodes[pid] = GraphNode(
                id=pid, label=p.title, group="paper",
                properties={"side": "B", "domain": domain_b, "year": p.year, "citations": p.citation_count, "source": p.source, "authors": [a.name for a in p.authors], "keywords": p.keywords[:6]},
            )
            edges.append(GraphEdge(id=f"edge_domB_{pid}", source=dom_b_id, target=pid, relationship="has_topic", weight=0.45, evidence=[Evidence(id=f"ev_domB_{pid}", description=f"Paper from {domain_b} corpus.", confidence=0.95, supporting_paper_ids=[pid])]))

        for m in top_mechs:
            mid = f"mech:{m.mechanism_id}"
            nodes[mid] = GraphNode(
                id=mid, label=m.label, group="topic",
                properties={"side": "bridge", "description": m.description, "domain_a_score": m.domain_a_score, "domain_b_score": m.domain_b_score, "terms_a": m.matched_terms_a, "terms_b": m.matched_terms_b},
            )
            for pid in [x for x in m.paper_a_ids if x in nodes][:2]:
                edges.append(GraphEdge(id=f"edge_{pid}_{mid}", source=pid, target=mid, relationship="supports", weight=max(0.3, m.domain_a_score), evidence=[Evidence(id=f"ev_{pid}_{mid}", description=f"Matches {m.label} via: {', '.join(m.matched_terms_a[:4])}", confidence=min(0.95, 0.55 + m.domain_a_score * 0.4), supporting_paper_ids=[pid])]))
            for pid in [x for x in m.paper_b_ids if x in nodes][:2]:
                edges.append(GraphEdge(id=f"edge_{mid}_{pid}", source=mid, target=pid, relationship="supports", weight=max(0.3, m.domain_b_score), evidence=[Evidence(id=f"ev_{mid}_{pid}", description=f"Matches {m.label} via: {', '.join(m.matched_terms_b[:4])}", confidence=min(0.95, 0.55 + m.domain_b_score * 0.4), supporting_paper_ids=[pid])]))

        for b in top_bridges[:8]:
            if b.source_paper_id in nodes and b.target_paper_id in nodes:
                edges.append(GraphEdge(id=f"edge_{b.id}", source=b.source_paper_id, target=b.target_paper_id, relationship="related_to", weight=b.combined_score, evidence=[Evidence(id=f"ev_{b.id}", description=b.explanation, confidence=b.combined_score, supporting_paper_ids=[b.source_paper_id, b.target_paper_id])]))

        return list(nodes.values()), edges

    def _build_gaps(
        self,
        domain_a: str,
        domain_b: str,
        mechanism_matches: List[MechanismMatch],
        count_inter: Optional[int],
        maturity: str,
        domain_distance: float,
        analogy_score: float,
    ) -> List[ResearchGap]:
        gaps: List[ResearchGap] = []
        if mechanism_matches:
            top = mechanism_matches[0]
            gaps.append(
                ResearchGap(
                    id="gap_cross_primary",
                    title=f"Cross-Domain Mechanism Gap: {top.label}",
                    description=(
                        f"'{domain_a}' and '{domain_b}' are distant fields (distance {domain_distance:.0%}) "
                        f"that both rely on '{top.label}' (analogy {analogy_score:.0%}). "
                        f"OpenAlex index: {format_joint_count(count_inter)} ({maturity})."
                    ),
                    reason=f"Shared structural primitive expressed differently across fields ({', '.join(top.matched_terms_a[:3])} vs. {', '.join(top.matched_terms_b[:3])}).",
                    confidence=round(min(0.95, 0.45 + 0.5 * top.bridge_strength), 2),
                    relevant_node_ids=(top.paper_a_ids[:2] + top.paper_b_ids[:2]),
                )
            )
        for m in mechanism_matches[1:3]:
            if abs(m.domain_a_score - m.domain_b_score) > 0.12:
                stronger, weaker = (domain_a, domain_b) if m.domain_a_score > m.domain_b_score else (domain_b, domain_a)
                gaps.append(
                    ResearchGap(
                        id=f"gap_asym_{m.mechanism_id}",
                        title=f"Asymmetric Transfer Opportunity: {m.label}",
                        description=(
                            f"'{stronger}' uses '{m.label}' heavily ({max(m.domain_a_score, m.domain_b_score):.0%}) "
                            f"while '{weaker}' uses it sparingly ({min(m.domain_a_score, m.domain_b_score):.0%})."
                        ),
                        reason=f"Importing mature techniques from {stronger} into {weaker} could unlock unaddressed performance or explanatory gains.",
                        confidence=round(min(0.92, 0.4 + 0.5 * m.bridge_strength), 2),
                        relevant_node_ids=(m.paper_a_ids[:2] + m.paper_b_ids[:2]),
                    )
                )
        return gaps


class EvidenceNoveltyAgent:
    """Agent 4: Real abstract claims, limitation→method matching, pure-Python contradiction detection."""

    CONTRIBUTION_PAT = re.compile(r"\b(we propose|we present|we introduce|we develop|novel|outperforms|state-of-the-art)\b", re.I)
    LIMITATION_PAT = re.compile(r"\b(limited by|fails to|remains a challenge|challenging to|suffers from|drawback|major bottleneck|key bottleneck|is a bottleneck|struggles with|cannot|open problem|lack of|poorly understood|computationally expensive|scarce)\b", re.I)
    METHOD_PAT = re.compile(r"\b(using|via|based on|leverage|employ|trained with|optimized using|formulated as|modeled using)\b", re.I)
    RESULT_PAT = re.compile(r"\b(achieves|results show|demonstrate|significantly|improves|reduces|accuracy of|outperformed|yields)\b", re.I)
    FUTURE_PAT = re.compile(r"\b(future work|further research|remains to be explored|open question|next step)\b", re.I)

    POS_POLARITY = re.compile(r"\b(improves|effective|outperforms|increases|succeeds|robust|accurate|optimal|beneficial|enables|solves|achieves)\b", re.I)
    NEG_POLARITY = re.compile(r"\b(fails|ineffective|degrades|decreases|fragile|inaccurate|poor|unstable|unable|limited|struggles|does not)\b", re.I)

    def analyze(
        self,
        domain_a: str,
        domain_b: str,
        papers_a: List[Paper],
        papers_b: List[Paper],
        mechanism_matches: List[MechanismMatch],
    ) -> Tuple[List[ExtractedClaim], List[LimitationMethodPair], List[RealContradiction]]:
        claims = self._extract_claims(papers_a, domain_a) + self._extract_claims(papers_b, domain_b)
        lim_method_pairs = self._match_limitations_to_methods(claims, domain_a, domain_b)
        contradictions = self._detect_contradictions(claims)
        return claims, lim_method_pairs, contradictions

    def _extract_claims(self, papers: List[Paper], domain_label: str) -> List[ExtractedClaim]:
        claims: List[ExtractedClaim] = []
        for p in papers:
            if not p.abstract:
                continue
            conf_base = 0.55 + (0.15 if p.citation_count >= 50 else 0.08 if p.citation_count >= 10 else 0.0) + (0.10 if (p.year or 0) >= 2022 else 0.0)
            for s in _extract_sentences(p.abstract):
                ctype = None
                if self.LIMITATION_PAT.search(s):
                    ctype = "limitation"
                elif self.FUTURE_PAT.search(s):
                    ctype = "future_work"
                elif self.CONTRIBUTION_PAT.search(s):
                    ctype = "contribution"
                elif self.RESULT_PAT.search(s):
                    ctype = "result"
                elif self.METHOD_PAT.search(s):
                    ctype = "method"
                if not ctype:
                    continue
                m_scores, _ = score_text_mechanisms(s)
                claims.append(
                    ExtractedClaim(
                        id=f"claim_{uuid.uuid4().hex[:8]}",
                        type=ctype,
                        text=s,
                        confidence=round(min(0.95, conf_base), 2),
                        source_paper_id=p.id,
                        source_title=p.title,
                        domain=domain_label,
                        mechanisms=list(m_scores.keys()),
                    )
                )
        return claims[:80]

    def _match_limitations_to_methods(
        self,
        claims: List[ExtractedClaim],
        domain_a: str,
        domain_b: str,
    ) -> List[LimitationMethodPair]:
        pairs: List[LimitationMethodPair] = []
        for src_dom, tgt_dom in [(domain_a, domain_b), (domain_b, domain_a)]:
            lims = [c for c in claims if c.domain == src_dom and c.type in ("limitation", "future_work") and c.mechanisms]
            sols = [c for c in claims if c.domain == tgt_dom and c.type in ("method", "contribution", "result") and c.mechanisms]
            for lim in lims:
                lim_set = set(lim.mechanisms)
                for sol in sols:
                    shared = lim_set & set(sol.mechanisms)
                    if not shared:
                        continue
                    best_mid = sorted(shared)[0]
                    score = round(min(0.95, 0.55 + 0.15 * len(shared)), 2)
                    pairs.append(
                        LimitationMethodPair(
                            id=f"lm_{uuid.uuid4().hex[:8]}",
                            source_domain=src_dom,
                            target_domain=tgt_dom,
                            limitation_text=lim.text,
                            limitation_paper_id=lim.source_paper_id,
                            limitation_paper_title=lim.source_title,
                            method_text=sol.text,
                            method_paper_id=sol.source_paper_id,
                            method_paper_title=sol.source_title,
                            shared_mechanism=MECHANISMS[best_mid]["label"],
                            score=score,
                            rationale=(
                                f"Both statements involve '{MECHANISMS[best_mid]['label']}': "
                                f"{tgt_dom} offers a working approach that may directly address this open limitation in {src_dom}."
                            ),
                        )
                    )
        pairs.sort(key=lambda x: x.score, reverse=True)
        deduped: List[LimitationMethodPair] = []
        seen = set()
        for pair in pairs:
            key = (pair.limitation_paper_id, pair.method_paper_id)
            if key not in seen:
                seen.add(key)
                deduped.append(pair)
            if len(deduped) >= 8:
                break
        return deduped

    def _detect_contradictions(self, claims: List[ExtractedClaim]) -> List[RealContradiction]:
        if len(claims) < 2:
            return []
        vecs = compute_tfidf_vectors([c.text for c in claims], use_bigrams=False, max_features=800)
        contradictions: List[RealContradiction] = []
        for i in range(len(claims)):
            ci = claims[i]
            pi_pos = bool(self.POS_POLARITY.search(ci.text))
            pi_neg = bool(self.NEG_POLARITY.search(ci.text))
            if pi_pos == pi_neg:
                continue
            for j in range(i + 1, len(claims)):
                cj = claims[j]
                if ci.source_paper_id == cj.source_paper_id:
                    continue
                sim = sparse_cosine(vecs[i], vecs[j])
                if sim < 0.25:
                    continue
                pj_pos = bool(self.POS_POLARITY.search(cj.text))
                pj_neg = bool(self.NEG_POLARITY.search(cj.text))
                if pj_pos == pj_neg:
                    continue
                if (pi_pos and pj_neg) or (pi_neg and pj_pos):
                    shared_terms = shared_top_terms(vecs[i], vecs[j], top_k=4)
                    contradictions.append(
                        RealContradiction(
                            id=f"contra_{uuid.uuid4().hex[:8]}",
                            description=f"Opposing findings around {', '.join(shared_terms[:3]) or 'shared claim'} ({ci.domain} vs {cj.domain})",
                            confidence=round(min(0.95, sim * 1.4), 2),
                            shared_terms=shared_terms,
                            evidence={
                                "claim_1": {"text": ci.text, "source_id": ci.source_paper_id, "source_title": ci.source_title, "domain": ci.domain},
                                "claim_2": {"text": cj.text, "source_id": cj.source_paper_id, "source_title": cj.source_title, "domain": cj.domain},
                            },
                        )
                    )
        contradictions.sort(key=lambda c: c.confidence, reverse=True)
        return contradictions[:6]


class HypothesisSynthesisAgent:
    """Agent 5: Synthesizes falsifiable cross-domain opportunities & protocols citing real papers."""

    def synthesize(
        self,
        domain_a: str,
        domain_b: str,
        domain_distance: float,
        analogy_score: float,
        white_space_novelty: Optional[float],
        opportunity_score: float,
        maturity_stage: str,
        intersection_count: Optional[int],
        mechanism_matches: List[MechanismMatch],
        bridges: List[CrossDomainBridge],
        lim_method_pairs: List[LimitationMethodPair],
        intersection_papers: List[Paper],
    ) -> List[CrossDomainOpportunity]:
        opportunities: List[CrossDomainOpportunity] = []
        inter_ids = [p.id for p in intersection_papers[:5]]
        joint_count = format_joint_count(intersection_count)
        novelty_for_score = NEUTRAL_NOVELTY if white_space_novelty is None else white_space_novelty

        for pair in lim_method_pairs[:3]:
            opportunities.append(
                CrossDomainOpportunity(
                    id=f"opp_transfer_{uuid.uuid4().hex[:8]}",
                    title=f"Apply {pair.target_domain.title()} '{pair.shared_mechanism}' to {pair.source_domain.title()}",
                    domain_a=domain_a,
                    domain_b=domain_b,
                    summary=f"A documented limitation in {pair.source_domain} shares '{pair.shared_mechanism}' with an established method in {pair.target_domain}.",
                    reasoning=pair.rationale,
                    shared_mechanisms=[pair.shared_mechanism],
                    domain_distance=domain_distance,
                    analogy_score=analogy_score,
                    white_space_novelty=white_space_novelty,
                    opportunity_score=round(min(0.99, 0.5 * opportunity_score + 0.5 * pair.score), 4),
                    existing_intersection_count=intersection_count,
                    maturity_stage=maturity_stage,
                    research_question=f"Can the '{pair.shared_mechanism}' approach from {pair.target_domain} (see '{pair.method_paper_title[:65]}') overcome the limitation reported in {pair.source_domain} ('{pair.limitation_paper_title[:65]}')?",
                    hypothesis=f"Translating the structural principle behind {pair.target_domain}'s method into {pair.source_domain}'s formulation will measurably reduce the limitation: \"{pair.limitation_text[:140]}...\"",
                    experimental_protocol=f"1. Formalize the mapping between variables in {pair.source_domain} and {pair.target_domain} under '{pair.shared_mechanism}'. 2. Reproduce '{pair.limitation_paper_title[:60]}' as baseline. 3. Substitute the {pair.target_domain} mechanism and benchmark against {len(inter_ids)} existing intersection works.",
                    potential_applications=[f"Hybrid {pair.source_domain}–{pair.target_domain} methodology", f"Addressing open bottlenecks in {pair.source_domain}", "Cross-disciplinary benchmark paper"],
                    supporting_papers_a=[pair.limitation_paper_id] if pair.source_domain == domain_a else [pair.method_paper_id],
                    supporting_papers_b=[pair.method_paper_id] if pair.target_domain == domain_b else [pair.limitation_paper_id],
                    intersection_papers=inter_ids,
                    confidence=pair.score,
                )
            )

        for m in mechanism_matches[:3]:
            if len(opportunities) >= 5:
                break
            related_bridges = [b for b in bridges if m.label in b.shared_mechanisms][:2]
            supp_a = list(dict.fromkeys([b.source_paper_id for b in related_bridges] + m.paper_a_ids[:2]))[:4]
            supp_b = list(dict.fromkeys([b.target_paper_id for b in related_bridges] + m.paper_b_ids[:2]))[:4]
            local_opp = round(min(0.99, 0.45 * math.sqrt(domain_distance * m.bridge_strength) + 0.35 * novelty_for_score + 0.20 * analogy_score), 4)
            opportunities.append(
                CrossDomainOpportunity(
                    id=f"opp_mech_{m.mechanism_id}",
                    title=f"Bridge {domain_a.title()} & {domain_b.title()} via {m.label}",
                    domain_a=domain_a,
                    domain_b=domain_b,
                    summary=m.description,
                    reasoning=f"Strong shared usage of '{m.label}' across distant fields (distance {domain_distance:.0%}, bridge strength {m.bridge_strength:.0%}, OpenAlex intersection: {joint_count} — {maturity_stage}).",
                    shared_mechanisms=[m.label],
                    domain_distance=domain_distance,
                    analogy_score=m.bridge_strength,
                    white_space_novelty=white_space_novelty,
                    opportunity_score=local_opp,
                    existing_intersection_count=intersection_count,
                    maturity_stage=maturity_stage,
                    research_question=f"What unified mathematical or algorithmic framework explains both {', '.join(m.matched_terms_a[:2]) or domain_a} in {domain_a} and {', '.join(m.matched_terms_b[:2]) or domain_b} in {domain_b}?",
                    hypothesis=f"Because both {domain_a} and {domain_b} optimize or constrain '{m.label}', cross-pollinating design principles between them can unlock a novel paradigm analogous to biological synapses inspiring artificial neural networks.",
                    experimental_protocol=f"1. Construct a Rosetta Stone glossary mapping {', '.join(m.matched_terms_a[:3]) or 'core variables'} to {', '.join(m.matched_terms_b[:3]) or 'analogous variables'}. 2. Test whether theoretical bounds or empirical gains transfer across canonical datasets. 3. Compare novelty against existing A∩B work ({joint_count}).",
                    potential_applications=[f"Unified {m.label.lower()} theory", "Cross-domain inspired algorithm or tool", "High-novelty grant direction"],
                    supporting_papers_a=supp_a,
                    supporting_papers_b=supp_b,
                    intersection_papers=inter_ids,
                    confidence=round(min(0.95, 0.45 + 0.5 * m.bridge_strength), 2),
                )
            )

        if not opportunities:
            opportunities.append(
                CrossDomainOpportunity(
                    id="opp_exploratory",
                    title=f"Exploratory Cross-Domain Synthesis: {domain_a.title()} × {domain_b.title()}",
                    domain_a=domain_a,
                    domain_b=domain_b,
                    summary=f"Limited overlapping mechanism terminology detected across {domain_a} and {domain_b}.",
                    reasoning=f"Distance is {domain_distance:.0%}; OpenAlex index: {joint_count} ({maturity_stage}).",
                    shared_mechanisms=[],
                    domain_distance=domain_distance,
                    analogy_score=analogy_score,
                    white_space_novelty=white_space_novelty,
                    opportunity_score=opportunity_score,
                    existing_intersection_count=intersection_count,
                    maturity_stage=maturity_stage,
                    research_question=f"Which specific bottleneck in {domain_a} is structurally isomorphic to a solved problem in {domain_b}?",
                    hypothesis=f"Refining both domains to concrete mechanisms may reveal transferable principles across this {maturity_stage} intersection.",
                    experimental_protocol="1. Narrow both queries to a specific mechanism or failure mode. 2. Re-run discovery.",
                    potential_applications=["Scoping review", "Exploratory problem framing"],
                    supporting_papers_a=[],
                    supporting_papers_b=[],
                    intersection_papers=inter_ids,
                    confidence=0.4,
                )
            )

        opportunities.sort(key=lambda o: o.opportunity_score, reverse=True)
        return opportunities
