"""
Single-Topic Interdisciplinary Discovery Radar.

Core product flow:
  The user enters ONE research topic (e.g., "vector embeddings", "CRISPR gene editing",
  "solid-state batteries", "large language models").

  The engine automatically:
    1. Decomposes the seed topic into its primary field, core mechanisms, concepts, and limitations.
    2. Scouts DIVERSE distant disciplines (max 1 per discipline group!) via BOTH:
       - Open-world Swanson ABC pivots (real OpenAlex B-term cross-field hits)
       - Cross-disciplinary mechanism atlas
    3. In parallel (rate-limit-safe Semaphore), builds a full interdisciplinary bridge dossier
       for each possibility: real papers, intersection count & trend, shared citations,
       how it works, what NEW interdisciplinary field it could lead to, Rosetta Stone,
       and an honest Skeptic verdict (including where the analogy breaks).
    4. Builds a clean non-overlapping radial constellation graph (seed at center,
       possibilities evenly arranged around it).
"""

import asyncio
import json
import logging
import math
import os
import re
import uuid
from typing import Any, Dict, List, Literal, Optional, Tuple

import httpx
from pydantic import BaseModel, Field

from app.core.config import settings
from app.cross_domain.agents import (
    DomainScoutAgent,
    EvidenceNoveltyAgent,
    MultiDomainResearchAgent,
    _best_excerpt,
    _compute_white_space_novelty,
    _domain_stop_words,
    build_domain_signature,
    fetch_intersection_trend,
    fetch_openalex_count,
    find_shared_citations,
)
from app.cross_domain.critic import build_deterministic_rosetta, evaluate_skeptic_deterministic
from app.cross_domain.mechanisms import (
    DOMAIN_ATLAS,
    MECHANISMS,
    infer_domain_group,
    score_text_mechanisms,
)
from app.cross_domain.models import (
    DomainSignature,
    MechanismMatch,
    RosettaRow,
    SharedCitation,
    SkepticVerdict,
    SwansonBridge,
    YearTrendPoint,
)
from app.cross_domain.text_math import compute_tfidf_vectors, sparse_cosine
from app.research.models import Paper

logger = logging.getLogger(__name__)


# Human-readable emergent field names when two mechanisms collide
_EMERGENT_FIELD_TEMPLATES: Dict[str, List[str]] = {
    "adaptive_plasticity": ["Adaptive {B} Dynamics", "Plasticity-Guided {A}"],
    "signal_propagation": ["Bio-Inspired Signal {B}", "Dynamic Propagation {A}"],
    "sparse_representation": ["Sparse Latent {B}", "Compressed Geometric {A}"],
    "feedback_homeostasis": ["Closed-Loop Homeostatic {A}", "Self-Regulating {B} Control"],
    "attention_gating": ["Selective Gating in {B}", "Attention-Driven {A}"],
    "network_topology": ["Topological {A}–{B} Networks", "Connectomic {B} Architecture"],
    "decentralized_swarm": ["Emergent Swarm {A}", "Decentralized {B} Intelligence"],
    "stochastic_optimization": ["Evolutionary Landscape {A}", "Stochastic Search for {B}"],
    "oscillation_sync": ["Resonant Phase-Synced {A}", "Oscillatory {B} Dynamics"],
    "immune_anomaly": ["Immuno-Inspired {B} Defense", "Self/Non-Self {A} Monitoring"],
    "diffusion_transport": ["Optimal-Transport {A}", "Diffusion-Driven {B} Synthesis"],
    "phase_criticality": ["Critical-Regime {A}", "Phase-Transition {B} Science"],
    "bayesian_inference": ["Active-Inference {B}", "Predictive Bayesian {A}"],
    "error_redundancy": ["Fault-Tolerant Self-Repairing {A}", "Redundant Resilient {B}"],
    "memory_retrieval": ["Associative Memory {B}", "Holographic Retrieval in {A}"],
    "hierarchical_multiscale": ["Multi-Scale Compositional {A}", "Hierarchical {B} Systems"],
    "game_incentives": ["Incentive-Aligned {A}", "Game-Theoretic {B} Design"],
    "energy_thermodynamics": ["Metabolic / Low-Energy {A}", "Thermodynamic {B} Computing"],
    "self_assembly": ["Self-Assembling {A}", "Morphogenetic {B} Engineering"],
    "causal_intervention": ["Causal Mechanistic {B}", "Interventional {A} Science"],
}


class RadarNode(BaseModel):
    id: str
    label: str
    subtitle: str = ""
    role: Literal["seed", "possibility"]
    discipline_group: str = ""
    x: float
    y: float
    score: float = 0.0
    maturity_stage: str = ""
    mechanism_label: str = ""


class RadarEdge(BaseModel):
    id: str
    source: str
    target: str
    label: str
    weight: float


class PossibilityCard(BaseModel):
    id: str
    target_domain: str
    discipline_group: str
    source_channel: Literal["atlas", "swanson_abc", "hybrid"]
    emergent_topic_name: str
    headline: str
    why_it_connects: str
    how_it_works: str
    what_it_could_become: str
    research_question: str
    potential_applications: List[str] = Field(default_factory=list)
    domain_distance: float
    analogy_score: float
    white_space_novelty: float
    opportunity_score: float
    existing_intersection_count: int
    maturity_stage: Literal["white-space", "emerging", "active", "saturated"]
    shared_mechanisms: List[MechanismMatch] = Field(default_factory=list)
    rosetta_stone: List[RosettaRow] = Field(default_factory=list)
    skeptic_verdict: SkepticVerdict
    shared_citations: List[SharedCitation] = Field(default_factory=list)
    intersection_trend: List[YearTrendPoint] = Field(default_factory=list)
    seed_excerpt: str = ""
    seed_paper_title: str = ""
    seed_paper_url: str = ""
    target_excerpt: str = ""
    target_paper_title: str = ""
    target_paper_url: str = ""
    target_papers: List[Paper] = Field(default_factory=list)
    intersection_papers: List[Paper] = Field(default_factory=list)


class TopicRadarResult(BaseModel):
    seed_topic: str
    max_year: Optional[int] = None
    seed_signature: DomainSignature
    seed_limitations: List[str] = Field(default_factory=list)
    seed_papers: List[Paper] = Field(default_factory=list)
    possibilities: List[PossibilityCard] = Field(default_factory=list)
    swanson_pivots: List[SwansonBridge] = Field(default_factory=list)
    radar_nodes: List[RadarNode] = Field(default_factory=list)
    radar_edges: List[RadarEdge] = Field(default_factory=list)
    llm_enhanced: bool = False
    summary: Dict[str, Any] = Field(default_factory=dict)


def _short_label(text: str, max_words: int = 3) -> str:
    words = [w for w in text.strip().split() if w.lower() not in {"and", "of", "the", "for", "in"}]
    return " ".join(words[:max_words]).title()


def _name_emergent_topic(seed: str, target: str, top_mech: Optional[MechanismMatch]) -> str:
    seed_short = _short_label(seed, 2)
    target_short = _short_label(target, 2)
    if top_mech and top_mech.mechanism_id in _EMERGENT_FIELD_TEMPLATES:
        tpl = _EMERGENT_FIELD_TEMPLATES[top_mech.mechanism_id][0]
        return tpl.format(A=seed_short, B=target_short)
    return f"{seed_short}–{target_short} Synthesis"


def _select_diverse_targets(
    seed_topic: str,
    sig_seed: DomainSignature,
    swanson_pivots: List[SwansonBridge],
    max_results: int = 5,
) -> List[Dict[str, str]]:
    """
    Pick up to max_results maximally DIVERSE distant disciplines (max 1 per discipline group!).
    Merges open-world Swanson ABC pivots with scored atlas domains.
    """
    seed_low = seed_topic.lower()
    seed_group = infer_domain_group(seed_topic)
    seed_fields_low = {f.lower() for f in sig_seed.top_fields}
    seed_tokens = set(re.findall(r"[a-zA-Z]{3,}", seed_low))
    mechs_seed = sig_seed.mechanism_scores

    candidates: List[Dict[str, Any]] = []

    # 1. Atlas candidates ranked by mechanism overlap × distance bonus
    for entry in DOMAIN_ATLAS:
        dname = entry["domain"]
        dlow = dname.lower()
        dgroup = entry["group"]
        if dlow in seed_low or seed_low in dlow:
            continue
        dtokens = set(re.findall(r"[a-zA-Z]{3,}", dlow))
        if seed_tokens and dtokens and len(seed_tokens & dtokens) / max(1, len(seed_tokens | dtokens)) >= 0.34:
            continue
        # Strongly discourage staying in the same discipline group as the seed topic!
        same_group = dgroup == seed_group and seed_group != "general"
        if same_group:
            continue

        cand_mechs = set(entry["mechanisms"])
        shared = [m for m in cand_mechs if mechs_seed.get(m, 0.0) > 0.05]
        if mechs_seed and shared:
            analogy = sum(mechs_seed[m] for m in shared) / max(1.0, min(len(cand_mechs), 4))
            # Bonus for matching the seed topic's strongest mechanisms
            top_seed = sorted(mechs_seed.items(), key=lambda x: x[1], reverse=True)[:3]
            top_hit = sum(1 for m, _ in top_seed if m in cand_mechs)
            score = min(1.0, analogy) + 0.15 * top_hit
        else:
            score = 0.20 + 0.05 * len(cand_mechs)
        candidates.append({
            "domain": dname,
            "group": dgroup,
            "channel": "atlas",
            "score": score,
            "swanson_b": "",
        })

    # 2. Open-world Swanson ABC pivots (real fields outside seed's OpenAlex field!)
    for sw in swanson_pivots:
        tf = sw.target_field.strip()
        if not tf or tf.lower() in seed_fields_low or tf.lower() in seed_low:
            continue
        tf_group = infer_domain_group(tf)
        if tf_group == seed_group and seed_group != "general":
            continue
        candidates.append({
            "domain": tf.lower(),
            "group": tf_group if tf_group != "general" else f"swanson_{tf.lower()[:12]}",
            "channel": "swanson_abc",
            "score": 0.92,  # Reward genuinely open-world cross-field hits
            "swanson_b": sw.b_term,
        })

    candidates.sort(key=lambda c: c["score"], reverse=True)

    # Enforce strict diversity: at most 1 possibility per discipline group
    picked: List[Dict[str, str]] = []
    used_groups = set()
    used_domains = set()
    for c in candidates:
        if c["group"] in used_groups or c["domain"] in used_domains:
            continue
        used_groups.add(c["group"])
        used_domains.add(c["domain"])
        picked.append({
            "domain": c["domain"],
            "group": c["group"],
            "channel": c["channel"],
            "swanson_b": c["swanson_b"],
        })
        if len(picked) >= max_results:
            break

    return picked


async def _optional_llm_polish_cards(
    seed_topic: str,
    cards: List[PossibilityCard],
    llm_provider: Optional[str],
    llm_api_key: Optional[str],
) -> bool:
    """Optionally enrich emergent topic names, headlines, and how-it-works using Gemini/OpenAI."""
    gemini_key = (llm_api_key if llm_provider == "gemini" else None) or os.getenv("GEMINI_API_KEY")
    openai_key = (llm_api_key if llm_provider == "openai" else None) or os.getenv("OPENAI_API_KEY")

    provider, api_key = None, None
    if llm_provider == "openai" and openai_key:
        provider, api_key = "openai", openai_key
    elif llm_provider == "gemini" and gemini_key:
        provider, api_key = "gemini", gemini_key
    elif gemini_key:
        provider, api_key = "gemini", gemini_key
    elif openai_key:
        provider, api_key = "openai", openai_key
    if not provider or not api_key or not cards:
        return False

    summary_in = [
        {
            "id": c.id,
            "target_domain": c.target_domain,
            "mechanisms": [m.label for m in c.shared_mechanisms[:3]],
            "seed_paper": c.seed_paper_title,
            "target_paper": c.target_paper_title,
            "intersection_count": c.existing_intersection_count,
        }
        for c in cards
    ]
    prompt = (
        f"A scientist entered ONE research topic: '{seed_topic}'. "
        "Below are distinct interdisciplinary bridges found from real papers. "
        "For EACH item, write sharper, specific, grounded JSON fields: "
        '{"items": [{"id": str, "emergent_topic_name": str, "headline": str, "how_it_works": str, "what_it_could_become": str, "research_question": str}]}. '
        "Keep each field crisp (1-2 sentences). Ground strictly in the papers/mechanisms given.\n"
        f"{json.dumps(summary_in)}"
    )
    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            if provider == "gemini":
                url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent?key={api_key}"
                resp = await client.post(
                    url,
                    json={
                        "contents": [{"parts": [{"text": prompt}]}],
                        "generationConfig": {"responseMimeType": "application/json", "temperature": 0.3},
                    },
                )
                resp.raise_for_status()
                raw = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
            else:
                resp = await client.post(
                    "https://api.openai.com/v1/chat/completions",
                    headers={"Authorization": f"Bearer {api_key}"},
                    json={
                        "model": "gpt-4o-mini",
                        "temperature": 0.3,
                        "response_format": {"type": "json_object"},
                        "messages": [{"role": "user", "content": prompt}],
                    },
                )
                resp.raise_for_status()
                raw = resp.json()["choices"][0]["message"]["content"]
        cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw.strip())
        parsed = json.loads(cleaned)
        by_id = {c.id: c for c in cards}
        for item in parsed.get("items", []):
            card = by_id.get(item.get("id"))
            if not card:
                continue
            for field in ("emergent_topic_name", "headline", "how_it_works", "what_it_could_become", "research_question"):
                val = item.get(field)
                if isinstance(val, str) and val.strip():
                    setattr(card, field, val.strip())
            card.skeptic_verdict.llm_powered = True
        return True
    except Exception as e:
        logger.warning(f"Optional LLM card polish skipped ({provider}): {e}")
        return False


class InterdisciplinaryRadar:
    """Single-topic → diverse multi-field interdisciplinary discovery engine."""

    def __init__(self):
        self.scout = DomainScoutAgent()
        self.researcher = MultiDomainResearchAgent()
        self.evidencer = EvidenceNoveltyAgent()

    async def explore(
        self,
        topic: str,
        max_results: int = 5,
        max_year: Optional[int] = None,
        llm_provider: Optional[str] = None,
        llm_api_key: Optional[str] = None,
    ) -> TopicRadarResult:
        seed = topic.strip()
        if not seed:
            raise ValueError("Research topic cannot be empty")

        # 1. Fetch & decompose the scientist's ONE topic
        seed_papers = await self.researcher.fetch_corpus(seed, limit=14, max_year=max_year)
        sig_seed = build_domain_signature(seed, seed_papers)
        seed_claims = self.evidencer._extract_claims(seed_papers, seed)
        seed_limitations = [c.text for c in seed_claims if c.type in ("limitation", "future_work")][:5]

        # 2. Discover open-world Swanson ABC pivots + select maximally diverse distant targets
        swanson_pivots = await self.scout.discover_swanson_bridges(seed, sig_seed, max_year=max_year, limit=6)
        targets = _select_diverse_targets(seed, sig_seed, swanson_pivots, max_results=max_results)

        # 3. Fan out across all diverse targets with polite concurrency limit
        sem = asyncio.Semaphore(2)
        seed_vecs = compute_tfidf_vectors(
            [f"{p.title} {p.abstract}" for p in seed_papers],
            use_bigrams=True,
            max_features=800,
        )
        seed_paper_mechs = {p.id: score_text_mechanisms(f"{p.title} {p.abstract}") for p in seed_papers}

        async def _build_card(target: Dict[str, str]) -> Optional[PossibilityCard]:
            t_domain = target["domain"]
            async with sem:
                # Fetch target field papers + intersection papers + OpenAlex intersection count + trend
                t_papers, inter_papers, inter_count, trend = await asyncio.gather(
                    self.researcher.fetch_corpus(t_domain, limit=10, max_year=max_year),
                    self.researcher.fetch_corpus(f"{seed} {t_domain}", limit=5, max_year=max_year),
                    fetch_openalex_count(f"{seed} {t_domain}", max_year=max_year),
                    fetch_intersection_trend(f"{seed} {t_domain}", max_year=max_year),
                    return_exceptions=True,
                )
                t_list = t_papers if isinstance(t_papers, list) else []
                i_list = inter_papers if isinstance(inter_papers, list) else []
                i_count = inter_count if isinstance(inter_count, int) else 0
                t_trend = trend if isinstance(trend, list) else []

                if not t_list:
                    return None

                # Remove exact duplicate seed papers from target list
                seed_ids = {p.id for p in seed_papers}
                seed_titles = {p.title.lower().strip() for p in seed_papers}
                clean_t = [p for p in t_list if p.id not in seed_ids and p.title.lower().strip() not in seed_titles]
                if not clean_t:
                    clean_t = t_list

                sig_t = build_domain_signature(t_domain, clean_t)
                shared_cits = await find_shared_citations(seed_papers, clean_t, max_results=4)

                # Compute domain distance
                ca = {c.lower() for c in sig_seed.top_concepts}
                cb = {c.lower() for c in sig_t.top_concepts}
                c_jac = len(ca & cb) / max(1, len(ca | cb)) if (ca or cb) else 0.0
                domain_distance = round(min(1.0, max(0.35, 1.0 - c_jac + 0.12)), 4)

                # Shared universal mechanisms
                t_paper_mechs = {p.id: score_text_mechanisms(f"{p.title} {p.abstract}") for p in clean_t}
                mech_matches: List[MechanismMatch] = []
                for mid, meta in MECHANISMS.items():
                    sa = sig_seed.mechanism_scores.get(mid, 0.0)
                    sb = sig_t.mechanism_scores.get(mid, 0.0)
                    if sa > 0 and sb > 0:
                        terms_a: set[str] = set()
                        terms_b: set[str] = set()
                        pa_ids, pb_ids = [], []
                        for p in seed_papers:
                            sc, mt = seed_paper_mechs[p.id]
                            if mid in sc:
                                pa_ids.append(p.id)
                                terms_a.update(mt.get(mid, []))
                        for p in clean_t:
                            sc, mt = t_paper_mechs[p.id]
                            if mid in sc:
                                pb_ids.append(p.id)
                                terms_b.update(mt.get(mid, []))
                        mech_matches.append(
                            MechanismMatch(
                                mechanism_id=mid,
                                label=meta["label"],
                                description=meta["description"],
                                domain_a_score=sa,
                                domain_b_score=sb,
                                bridge_strength=round(math.sqrt(sa * sb), 4),
                                matched_terms_a=sorted(terms_a)[:6],
                                matched_terms_b=sorted(terms_b)[:6],
                                paper_a_ids=pa_ids[:5],
                                paper_b_ids=pb_ids[:5],
                            )
                        )
                mech_matches.sort(key=lambda m: m.bridge_strength, reverse=True)

                # Find best single Seed Paper <-> Target Paper pair
                stop_terms = _domain_stop_words(seed, t_domain)
                docs_pair = [f"{p.title} {p.abstract}" for p in seed_papers] + [f"{p.title} {p.abstract}" for p in clean_t]
                vecs_pair = compute_tfidf_vectors(docs_pair, extra_stop=stop_terms, use_bigrams=True, max_features=800)
                va = vecs_pair[: len(seed_papers)]
                vb = vecs_pair[len(seed_papers) :]

                best_score = -1.0
                best_pa = seed_papers[0] if seed_papers else None
                best_pb = clean_t[0]
                best_sem = 0.0
                for i, pa in enumerate(seed_papers):
                    sa_m = seed_paper_mechs[pa.id][0]
                    for j, pb in enumerate(clean_t):
                        sb_m = t_paper_mechs[pb.id][0]
                        shared_m = [m for m in sa_m if m in sb_m]
                        sem_score = sparse_cosine(va[i], vb[j]) if (i < len(va) and j < len(vb)) else 0.0
                        ms = sum(math.sqrt(sa_m[m] * sb_m[m]) for m in shared_m) / max(1.5, len(shared_m) * 0.7) if shared_m else 0.0
                        comb = 0.65 * min(1.0, ms) + 0.35 * min(1.0, sem_score * 2.5)
                        if comb > best_score:
                            best_score, best_pa, best_pb, best_sem = comb, pa, pb, sem_score

                # Corpus-level analogy score
                all_mids = list(MECHANISMS.keys())
                mva = [sig_seed.mechanism_scores.get(m, 0.0) for m in all_mids]
                mvb = [sig_t.mechanism_scores.get(m, 0.0) for m in all_mids]
                na = math.sqrt(sum(x * x for x in mva))
                nb = math.sqrt(sum(x * x for x in mvb))
                mech_cos = sum(x * y for x, y in zip(mva, mvb)) / (na * nb) if (na > 0 and nb > 0) else 0.0
                analogy_score = round(min(1.0, 0.55 * mech_cos + 0.35 * max(0.0, best_score) + min(0.12, len(shared_cits) * 0.04)), 4)

                # If OpenAlex returned 0 on count lookup AND returned intersection papers, avoid false 0
                if i_count == 0 and len(i_list) > 0:
                    i_count = len(i_list)
                white_space, maturity = _compute_white_space_novelty(i_count)
                synergy = math.sqrt(max(0.0, domain_distance * max(0.05, analogy_score)))
                opp_score = round(min(1.0, 0.58 * synergy + 0.42 * white_space * (0.35 + 0.65 * analogy_score)), 4)

                # Limitation -> method match check
                t_claims = self.evidencer._extract_claims(clean_t, t_domain)
                lim_pairs = self.evidencer._match_limitations_to_methods(seed_claims + t_claims, seed, t_domain)

                rosetta = build_deterministic_rosetta(seed, t_domain, mech_matches[:4])
                verdict = evaluate_skeptic_deterministic(
                    domain_a=seed,
                    domain_b=t_domain,
                    domain_distance=domain_distance,
                    analogy_score=analogy_score,
                    intersection_count=i_count,
                    maturity_stage=maturity,
                    mechanism_matches=mech_matches,
                    shared_citations=shared_cits,
                    lim_method_pairs=lim_pairs,
                    papers_a=seed_papers,
                    papers_b=clean_t,
                )

                top_m = mech_matches[0] if mech_matches else None
                emergent_name = _name_emergent_topic(seed, t_domain, top_m)

                if top_m:
                    ta = ", ".join(top_m.matched_terms_a[:3]) or seed
                    tb = ", ".join(top_m.matched_terms_b[:3]) or t_domain
                    why = (
                        f"Both '{seed}' ({ta}) and '{t_domain}' ({tb}) solve the same structural problem: "
                        f"{top_m.label}."
                    )
                    if shared_cits:
                        why += f" They even cite {len(shared_cits)} shared foundational work(s)."
                    how = (
                        f"Transfer the framing of {top_m.label.lower()} from '{t_domain}' into '{seed}'. "
                        f"For example, '{best_pb.title[:70]}' uses mechanisms analogous to '{best_pa.title[:70]}' "
                        f"(structural analogy {analogy_score:.0%}, abstract cosine {best_sem:.2f})."
                    )
                    if lim_pairs:
                        how += f" Potential direct fix: {lim_pairs[0].rationale}"
                    what_next = (
                        f"Combining these could seed a new line of inquiry in **{emergent_name}**, "
                        f"currently at the **{maturity}** stage ({i_count:,} OpenAlex works indexed together)."
                    )
                    rq = (
                        f"Can applying '{top_m.label}' principles from {t_domain} (e.g. {tb}) unlock new capabilities "
                        f"or solve open bottlenecks in {seed} (e.g. {ta})?"
                    )
                    apps = [
                        f"{emergent_name} framework or algorithm",
                        f"Cross-domain benchmark uniting {seed} & {t_domain}",
                        f"New grant/paper angle ({maturity} space)",
                    ]
                else:
                    why = f"Open-world semantic bridge between '{seed}' and '{t_domain}' via abstract term overlap (cosine {best_sem:.2f})."
                    how = f"Explore whether concepts from '{best_pb.title[:70]}' transfer to '{best_pa.title[:70]}'."
                    what_next = f"Early-stage exploratory intersection ({i_count:,} indexed works, {maturity})."
                    rq = f"Which shared mathematical bottleneck links {seed} with {t_domain}?"
                    apps = [f"{emergent_name} scoping study", "Cross-field literature synthesis"]

                top_terms_a = top_m.matched_terms_a[:3] if top_m else []
                top_terms_b = top_m.matched_terms_b[:3] if top_m else []

                return PossibilityCard(
                    id=f"poss_{uuid.uuid4().hex[:8]}",
                    target_domain=t_domain,
                    discipline_group=target["group"],
                    source_channel="swanson_abc" if target["channel"] == "swanson_abc" else "atlas",
                    emergent_topic_name=emergent_name,
                    headline=f"{seed.title()} + {t_domain.title()} → {emergent_name}",
                    why_it_connects=why,
                    how_it_works=how,
                    what_it_could_become=what_next,
                    research_question=rq,
                    potential_applications=apps,
                    domain_distance=domain_distance,
                    analogy_score=analogy_score,
                    white_space_novelty=white_space,
                    opportunity_score=opp_score,
                    existing_intersection_count=i_count,
                    maturity_stage=maturity,
                    shared_mechanisms=mech_matches[:4],
                    rosetta_stone=rosetta,
                    skeptic_verdict=verdict,
                    shared_citations=shared_cits,
                    intersection_trend=t_trend,
                    seed_excerpt=_best_excerpt(best_pa.abstract or best_pa.title, top_terms_a) if best_pa else "",
                    seed_paper_title=best_pa.title if best_pa else "",
                    seed_paper_url=best_pa.url if best_pa else "",
                    target_excerpt=_best_excerpt(best_pb.abstract or best_pb.title, top_terms_b),
                    target_paper_title=best_pb.title,
                    target_paper_url=best_pb.url,
                    target_papers=clean_t[:6],
                    intersection_papers=i_list[:4],
                )

        built = await asyncio.gather(*[_build_card(t) for t in targets], return_exceptions=True)
        cards = [c for c in built if isinstance(c, PossibilityCard)]
        cards.sort(key=lambda c: c.opportunity_score, reverse=True)

        # Optional LLM polish on all possibility cards in ONE fast batch call
        llm_enhanced = await _optional_llm_polish_cards(seed, cards, llm_provider, llm_api_key)

        # 4. Build guaranteed non-overlapping radial constellation graph
        nodes: List[RadarNode] = [
            RadarNode(
                id="seed",
                label=seed.title(),
                subtitle=sig_seed.top_fields[0] if sig_seed.top_fields else "Your Research Topic",
                role="seed",
                x=0.0,
                y=0.0,
                score=1.0,
            )
        ]
        edges: List[RadarEdge] = []
        radius = 300.0
        n_cards = max(1, len(cards))
        for idx, card in enumerate(cards):
            angle = -math.pi / 2 + (2 * math.pi * idx) / n_cards
            nx = round(radius * math.cos(angle), 1)
            ny = round(radius * math.sin(angle), 1)
            top_mech_lbl = card.shared_mechanisms[0].label if card.shared_mechanisms else "Analogy Bridge"
            nodes.append(
                RadarNode(
                    id=card.id,
                    label=card.target_domain.title(),
                    subtitle=card.emergent_topic_name,
                    role="possibility",
                    discipline_group=card.discipline_group,
                    x=nx,
                    y=ny,
                    score=card.opportunity_score,
                    maturity_stage=card.maturity_stage,
                    mechanism_label=top_mech_lbl,
                )
            )
            edges.append(
                RadarEdge(
                    id=f"e_{card.id}",
                    source="seed",
                    target=card.id,
                    label=top_mech_lbl,
                    weight=card.opportunity_score,
                )
            )

        summary = {
            "seed_topic": seed,
            "possibilities_found": len(cards),
            "discipline_groups_covered": len({c.discipline_group for c in cards}),
            "white_space_count": sum(1 for c in cards if c.maturity_stage == "white-space"),
            "emerging_count": sum(1 for c in cards if c.maturity_stage == "emerging"),
            "strong_isomorphisms": sum(1 for c in cards if c.skeptic_verdict.verdict == "Strong Isomorphism"),
            "shared_citations_total": sum(len(c.shared_citations) for c in cards),
            "max_year": max_year,
            "llm_enhanced": llm_enhanced,
        }

        return TopicRadarResult(
            seed_topic=seed,
            max_year=max_year,
            seed_signature=sig_seed,
            seed_limitations=seed_limitations,
            seed_papers=seed_papers[:8],
            possibilities=cards,
            swanson_pivots=swanson_pivots,
            radar_nodes=nodes,
            radar_edges=edges,
            llm_enhanced=llm_enhanced,
            summary=summary,
        )
