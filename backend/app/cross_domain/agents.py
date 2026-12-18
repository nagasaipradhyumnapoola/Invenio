"""
Specialized Multi-Agent Architecture for Cross-Domain Research Discovery.

Agents:
  1. DomainScoutAgent          — Analyzes Domain A & proposes distant high-analogy Domain B candidates
  2. MultiDomainResearchAgent  — Parallel federated fetch of Corpus A, Corpus B, and intersection A∩B + OpenAlex hit counts
  3. AnalogyCorrelationAgent   — Mechanism signatures, domain distance, domain-filtered LSA similarity, named clusters, bipartite KG
  4. EvidenceNoveltyAgent      — Real abstract claim extraction, A-limitation ↔ B-method matching, polarity contradiction detection
  5. HypothesisSynthesisAgent  — Transparent opportunity scoring, maturity staging, falsifiable hypotheses & protocols
"""

import asyncio
import logging
import math
import re
import uuid
from collections import Counter
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from app.core.config import settings
from app.core.http_client import get_http_client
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
)
from app.research.deduplicator import Deduplicator
from app.research.models import Paper
from app.research.normalizer import Normalizer
from app.research.ranking import RankingEngine
from app.research.registry import ProviderRegistry

logger = logging.getLogger(__name__)


# Generic high-level OpenAlex tags that add noise rather than domain signal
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


def _domain_stop_words(domain_a: str, domain_b: str) -> set[str]:
    words = set()
    for d in (domain_a, domain_b):
        for w in re.findall(r"[a-zA-Z]{3,}", d.lower()):
            words.add(w)
    return words


def _strip_domain_terms(text: str, stop_terms: set[str]) -> str:
    if not text:
        return ""
    tokens = re.findall(r"[a-zA-Z][a-zA-Z\-]{2,}", text.lower())
    return " ".join(t for t in tokens if t not in stop_terms)


def _compute_white_space_novelty(intersection_count: int) -> Tuple[float, str]:
    """
    Log-scaled novelty score in [0, 1] based on OpenAlex total intersection hit count.
    0 hits -> 1.0 (pure white-space)
    ~50 hits -> ~0.72 (white-space / emerging)
    ~1,000 hits -> ~0.50 (emerging)
    ~25,000 hits -> ~0.27 (active)
    ~500,000+ hits -> ~0.05 (saturated, e.g., 'neural networks' today)
    """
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


async def fetch_openalex_count(query: str) -> int:
    """Query OpenAlex meta.count cheaply (per-page=1) to measure real literature density."""
    client = get_http_client()
    try:
        resp = await client.get(
            f"{settings.OPENALEX_BASE_URL}/works",
            params={"search": query, "per-page": 1, "mailto": settings.OPENALEX_EMAIL},
        )
        if resp.status_code == 200:
            return int(resp.json().get("meta", {}).get("count", 0))
    except Exception as e:
        logger.warning(f"OpenAlex count lookup failed for '{query}': {e}")
    return 0


def build_domain_signature(domain: str, papers: List[Paper], total_count: int = 0) -> DomainSignature:
    """Compute a domain's concept, keyword, field, and universal mechanism profile."""
    concept_counter: Counter[str] = Counter()
    field_counter: Counter[str] = Counter()
    mech_totals: Dict[str, float] = {m: 0.0 for m in MECHANISMS}
    mech_docs: Dict[str, int] = {m: 0 for m in MECHANISMS}

    for p in papers:
        for kw in p.keywords:
            k_low = kw.lower().strip()
            if not k_low or k_low.startswith("cs.") or k_low.startswith("q-bio."):
                continue
            if k_low in _STOP_CONCEPTS:
                field_counter[kw.strip()] += 1
            else:
                concept_counter[kw.strip()] += 1

        text = f"{p.title} {p.abstract}"
        p_scores, _ = score_text_mechanisms(text)
        for m_id, s in p_scores.items():
            mech_totals[m_id] += s
            mech_docs[m_id] += 1

    n = max(1, len(papers))
    norm_mechs: Dict[str, float] = {}
    for m_id, tot in mech_totals.items():
        if tot > 0:
            # Blend prevalence across corpus with average intensity
            prevalence = mech_docs[m_id] / n
            intensity = tot / max(1, mech_docs[m_id])
            norm_mechs[m_id] = round(min(1.0, (0.65 * prevalence + 0.35 * intensity)), 4)

    top_mechs = [
        MECHANISMS[m_id]["label"]
        for m_id, _ in sorted(norm_mechs.items(), key=lambda x: x[1], reverse=True)[:5]
    ]

    # Also extract TF-IDF phrases as fallback keywords when metadata tags are sparse
    top_keywords: List[str] = []
    corpus = [f"{p.title} {p.abstract}" for p in papers if p.title or p.abstract]
    if len(corpus) >= 2:
        try:
            vec = TfidfVectorizer(
                stop_words="english",
                max_features=40,
                ngram_range=(1, 2),
                min_df=1,
            )
            mat = vec.fit_transform(corpus)
            means = np.asarray(mat.mean(axis=0)).ravel()
            feats = vec.get_feature_names_out()
            order = means.argsort()[::-1]
            top_keywords = [
                feats[i]
                for i in order
                if feats[i] not in _STOP_CONCEPTS and len(feats[i]) > 3
            ][:10]
        except ValueError:
            pass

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
    Agent 1: Profiles Domain A and, in Auto-Discovery mode, finds genuinely
    distant candidate domains that share deep structural mechanisms.
    """

    def __init__(self, registry: Optional[ProviderRegistry] = None):
        self.registry = registry or ProviderRegistry()

    async def discover_candidates(
        self,
        domain_a: str,
        papers_a: List[Paper],
        top_k: int = 5,
    ) -> Tuple[DomainSignature, List[CandidateDomainScore]]:
        sig_a = build_domain_signature(domain_a, papers_a)
        group_a = infer_domain_group(domain_a)
        mechs_a = sig_a.mechanism_scores
        a_lower = domain_a.lower()

        scored: List[CandidateDomainScore] = []
        for entry in DOMAIN_ATLAS:
            cand_name = entry["domain"]
            cand_low = cand_name.lower()
            # Exclude self or nearly identical domains
            if cand_low in a_lower or a_lower in cand_low:
                continue
            cand_tokens = set(cand_low.split())
            a_tokens = set(a_lower.split())
            if cand_tokens and a_tokens and len(cand_tokens & a_tokens) / max(1, len(cand_tokens | a_tokens)) > 0.4:
                continue

            cand_mechs = set(entry["mechanisms"])
            # Overlap weighted by Domain A's actual extracted mechanism scores
            if mechs_a:
                shared_ids = [m for m in cand_mechs if mechs_a.get(m, 0) > 0.05]
                analogy_raw = sum(mechs_a.get(m, 0) for m in shared_ids) / max(1.0, min(len(cand_mechs), 4))
                analogy_preview = round(min(1.0, analogy_raw), 4)
            else:
                # Fallback to atlas overlap if Domain A papers had sparse text
                a_entry = next((e for e in DOMAIN_ATLAS if e["domain"] in a_lower or a_lower in e["domain"]), None)
                base_mechs = set(a_entry["mechanisms"]) if a_entry else {"network_topology", "feedback_homeostasis"}
                shared_ids = list(cand_mechs & base_mechs)
                analogy_preview = round(len(shared_ids) / max(1, len(cand_mechs | base_mechs)), 4)

            if not shared_ids:
                continue

            # Reward distant discipline groups!
            same_group = entry["group"] == group_a and group_a != "general"
            distance_est = 0.35 if same_group else 0.90
            shared_labels = [MECHANISMS[m]["label"] for m in sorted(shared_ids, key=lambda x: mechs_a.get(x, 0), reverse=True)[:4]]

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

        # Enrich top candidates with REAL OpenAlex intersection counts to rank white space!
        counts = await asyncio.gather(
            *[fetch_openalex_count(f"{domain_a} {c.domain}") for c in top_candidates],
            return_exceptions=True,
        )
        for cand, cnt in zip(top_candidates, counts):
            real_cnt = cnt if isinstance(cnt, int) else 0
            cand.existing_intersection_count = real_cnt
            novelty, _ = _compute_white_space_novelty(real_cnt)
            cand.discovery_score = round(
                0.40 * cand.analogy_preview + 0.30 * cand.distance_estimate + 0.30 * novelty,
                4,
            )

        top_candidates.sort(key=lambda c: c.discovery_score, reverse=True)
        return sig_a, top_candidates


class MultiDomainResearchAgent:
    """
    Agent 2: Fetches Corpus A, Corpus B, and existing intersection A∩B in parallel
    across OpenAlex, arXiv, and Crossref, plus exact OpenAlex hit counts.
    """

    def __init__(self):
        self.registry = ProviderRegistry()
        self.normalizer = Normalizer()
        self.deduplicator = Deduplicator()
        self.ranking = RankingEngine()

    async def fetch_corpus(self, query: str, limit: int = 18) -> List[Paper]:
        raw = await self.registry.search_all(query=query, limit_per_provider=max(10, limit))
        normalized = self.normalizer.normalize_list(raw)
        unique = self.deduplicator.deduplicate(normalized)
        ranked = self.ranking.rank(unique, query)
        return ranked[:limit]

    async def fetch_pair(
        self,
        domain_a: str,
        domain_b: str,
        limit_per_domain: int = 16,
        intersection_limit: int = 10,
        pre_fetched_a: Optional[List[Paper]] = None,
    ) -> Tuple[List[Paper], List[Paper], List[Paper], int, int, int]:
        tasks = [
            self._identity(pre_fetched_a) if pre_fetched_a is not None else self.fetch_corpus(domain_a, limit_per_domain),
            self.fetch_corpus(domain_b, limit_per_domain),
            self.fetch_corpus(f"{domain_a} {domain_b}", intersection_limit),
            fetch_openalex_count(domain_a),
            fetch_openalex_count(domain_b),
            fetch_openalex_count(f"{domain_a} {domain_b}"),
        ]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        papers_a = results[0] if isinstance(results[0], list) else []
        papers_b = results[1] if isinstance(results[1], list) else []
        inter_papers = results[2] if isinstance(results[2], list) else []
        count_a = results[3] if isinstance(results[3], int) else len(papers_a)
        count_b = results[4] if isinstance(results[4], int) else len(papers_b)
        count_inter = results[5] if isinstance(results[5], int) else len(inter_papers)

        # Ensure Corpus A and B don't duplicate the exact same paper across lists
        ids_a = {p.id for p in papers_a}
        titles_a = {p.title.lower().strip() for p in papers_a}
        clean_b = [p for p in papers_b if p.id not in ids_a and p.title.lower().strip() not in titles_a]

        return papers_a, clean_b, inter_papers, count_a, count_b, count_inter

    @staticmethod
    async def _identity(items: List[Paper]) -> List[Paper]:
        return items


class AnalogyCorrelationAgent:
    """
    Agent 3: Computes true cross-domain distance, mechanism-level analogies,
    domain-filtered semantic similarity, named topic clusters, and the bipartite KG.
    """

    def analyze(
        self,
        domain_a: str,
        domain_b: str,
        papers_a: List[Paper],
        papers_b: List[Paper],
        count_a: int,
        count_b: int,
        count_inter: int,
    ) -> Dict[str, Any]:
        sig_a = build_domain_signature(domain_a, papers_a, count_a)
        sig_b = build_domain_signature(domain_b, papers_b, count_b)

        # 1. Domain Distance (high when concepts, fields, and discipline groups diverge)
        concepts_a = {c.lower() for c in sig_a.top_concepts}
        concepts_b = {c.lower() for c in sig_b.top_concepts}
        if concepts_a or concepts_b:
            c_jaccard = len(concepts_a & concepts_b) / max(1, len(concepts_a | concepts_b))
        else:
            c_jaccard = 0.0

        fields_a = {f.lower() for f in sig_a.top_fields}
        fields_b = {f.lower() for f in sig_b.top_fields}
        if fields_a or fields_b:
            f_jaccard = len(fields_a & fields_b) / max(1, len(fields_a | fields_b))
        else:
            f_jaccard = 0.0

        group_a = infer_domain_group(domain_a)
        group_b = infer_domain_group(domain_b)
        group_bonus = 0.15 if (group_a != group_b and group_a != "general" and group_b != "general") else 0.0

        domain_distance = round(min(1.0, max(0.05, 1.0 - (0.65 * c_jaccard + 0.35 * f_jaccard) + group_bonus)), 4)

        # 2. Structural Mechanism Matches (shared abstract primitives across both fields!)
        paper_mechs_a: Dict[str, Tuple[Dict[str, float], Dict[str, List[str]]]] = {
            p.id: score_text_mechanisms(f"{p.title} {p.abstract}") for p in papers_a
        }
        paper_mechs_b: Dict[str, Tuple[Dict[str, float], Dict[str, List[str]]]] = {
            p.id: score_text_mechanisms(f"{p.title} {p.abstract}") for p in papers_b
        }

        mechanism_matches: List[MechanismMatch] = []
        for mech_id, meta in MECHANISMS.items():
            sa = sig_a.mechanism_scores.get(mech_id, 0.0)
            sb = sig_b.mechanism_scores.get(mech_id, 0.0)
            if sa > 0 and sb > 0:
                # Geometric mean rewards strong presence in BOTH domains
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

        # Cosine similarity over the universal mechanism vector
        all_mids = list(MECHANISMS.keys())
        vec_a = np.array([sig_a.mechanism_scores.get(m, 0.0) for m in all_mids])
        vec_b = np.array([sig_b.mechanism_scores.get(m, 0.0) for m in all_mids])
        denom = float(np.linalg.norm(vec_a) * np.linalg.norm(vec_b))
        mech_cosine = float(np.dot(vec_a, vec_b) / denom) if denom > 0 else 0.0

        # 3. Domain-Filtered Semantic Similarity (strip surface jargon of A and B)
        stop_terms = _domain_stop_words(domain_a, domain_b)
        docs_a = [_strip_domain_terms(f"{p.title} {p.abstract}", stop_terms) for p in papers_a]
        docs_b = [_strip_domain_terms(f"{p.title} {p.abstract}", stop_terms) for p in papers_b]
        sem_matrix = np.zeros((len(papers_a), len(papers_b)))
        if papers_a and papers_b and any(docs_a) and any(docs_b):
            try:
                tf = TfidfVectorizer(stop_words="english", max_features=2000, ngram_range=(1, 2), sublinear_tf=True)
                X = tf.fit_transform(docs_a + docs_b)
                Xa = X[: len(papers_a)]
                Xb = X[len(papers_a) :]
                sem_matrix = cosine_similarity(Xa, Xb)
            except ValueError:
                pass

        # 4. Pairwise Cross-Domain Bridges (Paper A ↔ Paper B via shared mechanisms + semantic analogy)
        bridges: List[CrossDomainBridge] = []
        for i, pa in enumerate(papers_a):
            sa_map, ma_terms = paper_mechs_a[pa.id]
            for j, pb in enumerate(papers_b):
                sb_map, mb_terms = paper_mechs_b[pb.id]
                shared_mids = [m for m in sa_map if m in sb_map]
                sem_score = float(sem_matrix[i, j]) if sem_matrix.size else 0.0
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

        # Overall analogy score blends corpus-level mechanism cosine and top bridge strength
        top_bridge_avg = (
            float(np.mean([b.combined_score for b in top_bridges[:5]])) if top_bridges else 0.0
        )
        analogy_score = round(min(1.0, 0.55 * mech_cosine + 0.45 * top_bridge_avg), 4)

        # 5. White-Space Novelty & Composite Opportunity Score
        white_space, maturity = _compute_white_space_novelty(count_inter)
        # High score requires BOTH genuine distance AND genuine mechanism analogy (multiplied, not just summed!)
        synergy = math.sqrt(max(0.0, domain_distance * analogy_score))
        opportunity_score = round(min(1.0, 0.60 * synergy + 0.40 * white_space * (0.4 + 0.6 * analogy_score)), 4)

        # 6. Named Topic Clusters (never "Research Subfield 1")
        clusters = self._build_named_clusters(domain_a, papers_a, "A") + self._build_named_clusters(domain_b, papers_b, "B")

        # 7. Bipartite Knowledge Graph (Domain A & B + Mechanism Bridges + Top Papers)
        graph_nodes, graph_edges = self._build_graph(
            domain_a, domain_b, papers_a, papers_b, mechanism_matches[:6], top_bridges[:10]
        )

        # 8. Structural Gaps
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
        corpus = [f"{p.title} {p.abstract}" for p in papers]
        try:
            vec = TfidfVectorizer(stop_words="english", max_features=300, ngram_range=(1, 2))
            X = vec.fit_transform(corpus)
            feats = vec.get_feature_names_out()
            from sklearn.cluster import KMeans
            k = min(3, max(2, len(papers) // 5))
            labels = KMeans(n_clusters=k, random_state=42, n_init="auto").fit_predict(X)
        except Exception:
            return []

        clusters: List[NamedCluster] = []
        for cid in range(k):
            idxs = [i for i, lbl in enumerate(labels) if lbl == cid]
            if not idxs:
                continue
            sub_mean = np.asarray(X[idxs].mean(axis=0)).ravel()
            top_idx = sub_mean.argsort()[-4:][::-1]
            top_terms = [feats[i] for i in top_idx if sub_mean[i] > 0]
            label = " / ".join(t.title() for t in top_terms[:2]) or f"{domain.title()} Cluster {cid + 1}"
            clusters.append(
                NamedCluster(
                    id=f"cluster_{tag}_{cid}",
                    name=label,
                    domain=domain,
                    top_terms=top_terms,
                    paper_ids=[papers[i].id for i in idxs],
                )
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
        nodes[dom_a_id] = GraphNode(
            id=dom_a_id,
            label=domain_a.title(),
            group="domain",
            properties={"side": "A", "paper_count": len(papers_a)},
        )
        nodes[dom_b_id] = GraphNode(
            id=dom_b_id,
            label=domain_b.title(),
            group="domain",
            properties={"side": "B", "paper_count": len(papers_b)},
        )

        # Include papers that participate in top bridges (capped to keep graph readable)
        paper_map_a = {p.id: p for p in papers_a}
        paper_map_b = {p.id: p for p in papers_b}
        used_a = list(dict.fromkeys([b.source_paper_id for b in top_bridges] + [p.id for p in papers_a[:4]]))[:7]
        used_b = list(dict.fromkeys([b.target_paper_id for b in top_bridges] + [p.id for p in papers_b[:4]]))[:7]

        for pid in used_a:
            p = paper_map_a.get(pid)
            if not p:
                continue
            nodes[pid] = GraphNode(
                id=pid,
                label=p.title,
                group="paper",
                properties={
                    "side": "A",
                    "domain": domain_a,
                    "year": p.year,
                    "citations": p.citation_count,
                    "source": p.source,
                    "authors": [a.name for a in p.authors],
                    "keywords": p.keywords[:6],
                },
            )
            edges.append(
                GraphEdge(
                    id=f"edge_domA_{pid}",
                    source=dom_a_id,
                    target=pid,
                    relationship="has_topic",
                    weight=0.45,
                    evidence=[Evidence(id=f"ev_domA_{pid}", description=f"Paper retrieved from {domain_a} corpus.", confidence=0.95, supporting_paper_ids=[pid])],
                )
            )

        for pid in used_b:
            p = paper_map_b.get(pid)
            if not p:
                continue
            nodes[pid] = GraphNode(
                id=pid,
                label=p.title,
                group="paper",
                properties={
                    "side": "B",
                    "domain": domain_b,
                    "year": p.year,
                    "citations": p.citation_count,
                    "source": p.source,
                    "authors": [a.name for a in p.authors],
                    "keywords": p.keywords[:6],
                },
            )
            edges.append(
                GraphEdge(
                    id=f"edge_domB_{pid}",
                    source=dom_b_id,
                    target=pid,
                    relationship="has_topic",
                    weight=0.45,
                    evidence=[Evidence(id=f"ev_domB_{pid}", description=f"Paper retrieved from {domain_b} corpus.", confidence=0.95, supporting_paper_ids=[pid])],
                )
            )

        # Shared mechanism bridge nodes in the middle connecting Domain A & B!
        for m in top_mechs:
            mid = f"mech:{m.mechanism_id}"
            nodes[mid] = GraphNode(
                id=mid,
                label=m.label,
                group="topic",
                properties={
                    "side": "bridge",
                    "description": m.description,
                    "domain_a_score": m.domain_a_score,
                    "domain_b_score": m.domain_b_score,
                    "terms_a": m.matched_terms_a,
                    "terms_b": m.matched_terms_b,
                },
            )
            for pid in [x for x in m.paper_a_ids if x in nodes][:2]:
                edges.append(
                    GraphEdge(
                        id=f"edge_{pid}_{mid}",
                        source=pid,
                        target=mid,
                        relationship="supports",
                        weight=max(0.3, m.domain_a_score),
                        evidence=[Evidence(
                            id=f"ev_{pid}_{mid}",
                            description=f"Matches {m.label} via: {', '.join(m.matched_terms_a[:4])}",
                            confidence=min(0.95, 0.55 + m.domain_a_score * 0.4),
                            supporting_paper_ids=[pid],
                        )],
                    )
                )
            for pid in [x for x in m.paper_b_ids if x in nodes][:2]:
                edges.append(
                    GraphEdge(
                        id=f"edge_{mid}_{pid}",
                        source=mid,
                        target=pid,
                        relationship="supports",
                        weight=max(0.3, m.domain_b_score),
                        evidence=[Evidence(
                            id=f"ev_{mid}_{pid}",
                            description=f"Matches {m.label} via: {', '.join(m.matched_terms_b[:4])}",
                            confidence=min(0.95, 0.55 + m.domain_b_score * 0.4),
                            supporting_paper_ids=[pid],
                        )],
                    )
                )

        # Direct cross-domain paper-to-paper analogy edges
        for b in top_bridges[:8]:
            if b.source_paper_id in nodes and b.target_paper_id in nodes:
                edges.append(
                    GraphEdge(
                        id=f"edge_{b.id}",
                        source=b.source_paper_id,
                        target=b.target_paper_id,
                        relationship="related_to",
                        weight=b.combined_score,
                        evidence=[
                            Evidence(
                                id=f"ev_{b.id}",
                                description=b.explanation,
                                confidence=b.combined_score,
                                supporting_paper_ids=[b.source_paper_id, b.target_paper_id],
                            )
                        ],
                    )
                )

        return list(nodes.values()), edges

    def _build_gaps(
        self,
        domain_a: str,
        domain_b: str,
        mechanism_matches: List[MechanismMatch],
        count_inter: int,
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
                        f"that both rely on '{top.label}' (analogy {analogy_score:.0%}), yet OpenAlex indexes "
                        f"{count_inter:,} joint papers ({maturity})."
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
    """
    Agent 4: Extracts REAL claims from paper abstracts (no synthetic fakes),
    matches Domain A limitations to Domain B methods via shared mechanisms,
    and detects polarity-based contradictions with higher precision.
    """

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
        # Keep unique paper pairs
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
        corpus = [c.text for c in claims]
        try:
            vec = TfidfVectorizer(stop_words="english", max_features=800)
            mat = vec.fit_transform(corpus)
            sim = cosine_similarity(mat)
            feats = vec.get_feature_names_out()
        except ValueError:
            return []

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
                if sim[i, j] < 0.25:
                    continue
                pj_pos = bool(self.POS_POLARITY.search(cj.text))
                pj_neg = bool(self.NEG_POLARITY.search(cj.text))
                if pj_pos == pj_neg:
                    continue
                # Require genuine opposite polarity
                if (pi_pos and pj_neg) or (pi_neg and pj_pos):
                    common = np.minimum(mat[i].toarray()[0], mat[j].toarray()[0])
                    top_idx = common.argsort()[-4:][::-1]
                    shared_terms = [feats[k] for k in top_idx if common[k] > 0]
                    contradictions.append(
                        RealContradiction(
                            id=f"contra_{uuid.uuid4().hex[:8]}",
                            description=f"Opposing findings around {', '.join(shared_terms[:3]) or 'shared claim'} ({ci.domain} vs {cj.domain})",
                            confidence=round(min(0.95, float(sim[i, j]) * 1.4), 2),
                            shared_terms=shared_terms,
                            evidence={
                                "claim_1": {
                                    "text": ci.text,
                                    "source_id": ci.source_paper_id,
                                    "source_title": ci.source_title,
                                    "domain": ci.domain,
                                },
                                "claim_2": {
                                    "text": cj.text,
                                    "source_id": cj.source_paper_id,
                                    "source_title": cj.source_title,
                                    "domain": cj.domain,
                                },
                            },
                        )
                    )
        contradictions.sort(key=lambda c: c.confidence, reverse=True)
        return contradictions[:6]


class HypothesisSynthesisAgent:
    """
    Agent 5: Synthesizes concrete, falsifiable cross-domain research opportunities
    citing real papers from Domain A, Domain B, and the existing intersection A∩B.
    """

    def synthesize(
        self,
        domain_a: str,
        domain_b: str,
        domain_distance: float,
        analogy_score: float,
        white_space_novelty: float,
        opportunity_score: float,
        maturity_stage: str,
        intersection_count: int,
        mechanism_matches: List[MechanismMatch],
        bridges: List[CrossDomainBridge],
        lim_method_pairs: List[LimitationMethodPair],
        intersection_papers: List[Paper],
    ) -> List[CrossDomainOpportunity]:
        opportunities: List[CrossDomainOpportunity] = []
        inter_ids = [p.id for p in intersection_papers[:5]]

        # 1. Opportunity grounded in a Limitation -> Method cross-domain transfer
        for pair in lim_method_pairs[:3]:
            opportunities.append(
                CrossDomainOpportunity(
                    id=f"opp_transfer_{uuid.uuid4().hex[:8]}",
                    title=f"Apply {pair.target_domain.title()} '{pair.shared_mechanism}' to {pair.source_domain.title()}",
                    domain_a=domain_a,
                    domain_b=domain_b,
                    summary=(
                        f"A documented limitation in {pair.source_domain} shares the '{pair.shared_mechanism}' "
                        f"mechanism with an established method in {pair.target_domain}."
                    ),
                    reasoning=pair.rationale,
                    shared_mechanisms=[pair.shared_mechanism],
                    domain_distance=domain_distance,
                    analogy_score=analogy_score,
                    white_space_novelty=white_space_novelty,
                    opportunity_score=round(min(0.99, 0.5 * opportunity_score + 0.5 * pair.score), 4),
                    existing_intersection_count=intersection_count,
                    maturity_stage=maturity_stage,
                    research_question=(
                        f"Can the '{pair.shared_mechanism}' approach from {pair.target_domain} "
                        f"(see '{pair.method_paper_title[:65]}') overcome the limitation reported in "
                        f"{pair.source_domain} ('{pair.limitation_paper_title[:65]}')?"
                    ),
                    hypothesis=(
                        f"Translating the structural principle behind {pair.target_domain}'s method into "
                        f"{pair.source_domain}'s formulation will measurably reduce the limitation: "
                        f"\"{pair.limitation_text[:140]}...\""
                    ),
                    experimental_protocol=(
                        f"1. Formalize the mapping between variables in {pair.source_domain} and {pair.target_domain} "
                        f"under '{pair.shared_mechanism}'. "
                        f"2. Implement a minimal baseline reproducing '{pair.limitation_paper_title[:60]}'. "
                        f"3. Substitute the {pair.target_domain} mechanism and benchmark against the baseline and "
                        f"{len(inter_ids)} existing intersection studies."
                    ),
                    potential_applications=[
                        f"New hybrid {pair.source_domain}–{pair.target_domain} methodology",
                        f"Addressing open bottlenecks in {pair.source_domain}",
                        "Cross-disciplinary benchmark paper",
                    ],
                    supporting_papers_a=[pair.limitation_paper_id] if pair.source_domain == domain_a else [pair.method_paper_id],
                    supporting_papers_b=[pair.method_paper_id] if pair.target_domain == domain_b else [pair.limitation_paper_id],
                    intersection_papers=inter_ids,
                    confidence=pair.score,
                )
            )

        # 2. Opportunities from top shared structural mechanisms
        for m in mechanism_matches[:3]:
            if len(opportunities) >= 5:
                break
            related_bridges = [b for b in bridges if m.label in b.shared_mechanisms][:2]
            supp_a = list(dict.fromkeys([b.source_paper_id for b in related_bridges] + m.paper_a_ids[:2]))[:4]
            supp_b = list(dict.fromkeys([b.target_paper_id for b in related_bridges] + m.paper_b_ids[:2]))[:4]
            local_opp = round(
                min(0.99, 0.45 * math.sqrt(domain_distance * m.bridge_strength) + 0.35 * white_space_novelty + 0.20 * analogy_score),
                4,
            )
            opportunities.append(
                CrossDomainOpportunity(
                    id=f"opp_mech_{m.mechanism_id}",
                    title=f"Bridge {domain_a.title()} & {domain_b.title()} via {m.label}",
                    domain_a=domain_a,
                    domain_b=domain_b,
                    summary=m.description,
                    reasoning=(
                        f"Detected strong shared usage of '{m.label}' across distant fields "
                        f"(distance {domain_distance:.0%}, bridge strength {m.bridge_strength:.0%}, "
                        f"OpenAlex intersection count: {intersection_count:,} — {maturity_stage}). "
                        f"Terms in {domain_a}: {', '.join(m.matched_terms_a[:4]) or 'general'}. "
                        f"Terms in {domain_b}: {', '.join(m.matched_terms_b[:4]) or 'general'}."
                    ),
                    shared_mechanisms=[m.label],
                    domain_distance=domain_distance,
                    analogy_score=m.bridge_strength,
                    white_space_novelty=white_space_novelty,
                    opportunity_score=local_opp,
                    existing_intersection_count=intersection_count,
                    maturity_stage=maturity_stage,
                    research_question=(
                        f"What unified mathematical or algorithmic framework explains both "
                        f"{', '.join(m.matched_terms_a[:2]) or domain_a} in {domain_a} and "
                        f"{', '.join(m.matched_terms_b[:2]) or domain_b} in {domain_b}?"
                    ),
                    hypothesis=(
                        f"Because both {domain_a} and {domain_b} optimize or constrain '{m.label}', "
                        f"cross-pollinating design principles between them will produce a novel paradigm "
                        f"analogous to how biological synapses inspired artificial neural networks."
                    ),
                    experimental_protocol=(
                        f"1. Construct a Rosetta Stone glossary mapping {', '.join(m.matched_terms_a[:3]) or 'core variables'} "
                        f"to {', '.join(m.matched_terms_b[:3]) or 'analogous variables'}. "
                        f"2. Test whether theoretical bounds or empirical gains from one field transfer to a canonical "
                        f"dataset in the other. 3. Compare novelty against existing A∩B works ({intersection_count:,} indexed)."
                    ),
                    potential_applications=[
                        f"Unified {m.label.lower()} theory across {domain_a} and {domain_b}",
                        f"Bio/physics-inspired algorithms or diagnostic tools",
                        "High-novelty grant or paper direction",
                    ],
                    supporting_papers_a=supp_a,
                    supporting_papers_b=supp_b,
                    intersection_papers=inter_ids,
                    confidence=round(min(0.95, 0.45 + 0.5 * m.bridge_strength), 2),
                )
            )

        # Fallback if very sparse abstracts yielded no mechanism matches
        if not opportunities:
            opportunities.append(
                CrossDomainOpportunity(
                    id="opp_exploratory",
                    title=f"Exploratory Cross-Domain Synthesis: {domain_a.title()} × {domain_b.title()}",
                    domain_a=domain_a,
                    domain_b=domain_b,
                    summary=f"Limited overlapping mechanism terminology detected across {domain_a} and {domain_b}.",
                    reasoning=(
                        f"Distance is {domain_distance:.0%} with {intersection_count:,} existing joint papers ({maturity_stage}). "
                        "A deeper full-text pass or narrower sub-topic query may uncover stronger structural analogies."
                    ),
                    shared_mechanisms=[],
                    domain_distance=domain_distance,
                    analogy_score=analogy_score,
                    white_space_novelty=white_space_novelty,
                    opportunity_score=opportunity_score,
                    existing_intersection_count=intersection_count,
                    maturity_stage=maturity_stage,
                    research_question=f"Which specific problem or bottleneck in {domain_a} is structurally isomorphic to a solved problem in {domain_b}?",
                    hypothesis=f"Refining both domains to concrete mechanisms may reveal transferable principles across this {maturity_stage} intersection.",
                    experimental_protocol="1. Narrow both queries to a specific mechanism or failure mode. 2. Re-run Invenio cross-domain discovery.",
                    potential_applications=["Scoping review", "Exploratory problem framing"],
                    supporting_papers_a=[],
                    supporting_papers_b=[],
                    intersection_papers=inter_ids,
                    confidence=0.4,
                )
            )

        opportunities.sort(key=lambda o: o.opportunity_score, reverse=True)
        return opportunities
