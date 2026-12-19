"""
Single-Topic Interdisciplinary Discovery Radar (v2 — Rule-Guided + Live Agent Chain).

Streams real step-by-step execution events (AGY-style chain) showing:
  1. analyze_seed          — Multi-source fetch (EuropePMC + arXiv + OpenAlex + Wikipedia) & mechanism extraction
  2. plan_search           — Guided query planning (priors + Swanson ABC + atlas, strict diversity)
  3. guided_search         — Targeted mechanism-anchored search across distant fields
  4. score_and_prune       — Hard specificity gate (rejects buzzword collisions) + 5-axis rubric + unique names
  5. audit_and_synthesize  — Rosetta Stone, Skeptic verdict, constellation graph, optional LLM upgrade
"""

import asyncio
import hashlib
import json
import logging
import math
import os
import re
import time
from typing import Any, AsyncGenerator, Dict, List, Literal, Optional, Set

import httpx
from pydantic import BaseModel, Field

from app.cross_domain.agents import (
    DomainScoutAgent,
    EvidenceNoveltyAgent,
    _best_excerpt,
    _compute_white_space_novelty,
    _domain_stop_words,
    build_domain_signature,
    fetch_intersection_trend,
    find_shared_citations,
)
from app.cross_domain.atlas_expanded import EXPANDED_ATLAS, THINKING_LENSES
from app.cross_domain.critic import build_deterministic_rosetta, evaluate_skeptic_deterministic
from app.cross_domain.mechanisms import (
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
from app.cross_domain.rules import (
    MECHANISM_SEARCH_ANCHORS,
    compute_5_axis_rating,
    filter_specific_terms,
    get_guided_targets,
    is_bridge_specific_enough,
    pick_unique_emergent_name,
)
from app.cross_domain.text_math import compute_tfidf_vectors, sparse_cosine
from app.cross_domain.web_search import (
    fetch_wikipedia_links,
    fetch_wikipedia_summary,
    guided_multi_source_search,
)
from app.research.models import Paper

logger = logging.getLogger(__name__)


class ChainStepEvent(BaseModel):
    step_id: str
    title: str
    status: Literal["running", "done", "warning"]
    summary: str = ""
    details: List[str] = Field(default_factory=list)
    duration_ms: int = 0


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
    lens: str = "mechanism"
    lens_label: str = "Mechanism Analogy"
    source_channel: Literal["guided", "atlas", "swanson_abc", "wikipedia_link"]
    search_query_used: str = ""
    emergent_topic_name: str
    headline: str
    why_it_connects: str
    how_it_works: str
    what_it_could_become: str
    research_question: str
    potential_applications: List[str] = Field(default_factory=list)
    rating_breakdown: Dict[str, float] = Field(default_factory=dict)
    domain_distance: float
    analogy_score: float
    white_space_novelty: Optional[float] = None
    opportunity_score: float
    existing_intersection_count: Optional[int] = None
    maturity_stage: Literal["white-space", "emerging", "active", "saturated", "unverified"]
    shared_mechanisms: List[MechanismMatch] = Field(default_factory=list)
    rosetta_stone: List[RosettaRow] = Field(default_factory=list)
    skeptic_verdict: SkepticVerdict
    shared_citations: List[SharedCitation] = Field(default_factory=list)
    intersection_trend: List[YearTrendPoint] = Field(default_factory=list)
    wiki_context: Optional[Dict[str, str]] = None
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
    seed_wiki: Optional[Dict[str, str]] = None
    max_year: Optional[int] = None
    seed_signature: DomainSignature
    seed_limitations: List[str] = Field(default_factory=list)
    seed_papers: List[Paper] = Field(default_factory=list)
    possibilities: List[PossibilityCard] = Field(default_factory=list)
    rejected_candidates: List[Dict[str, str]] = Field(default_factory=list)
    swanson_pivots: List[SwansonBridge] = Field(default_factory=list)
    execution_chain: List[ChainStepEvent] = Field(default_factory=list)
    radar_nodes: List[RadarNode] = Field(default_factory=list)
    radar_edges: List[RadarEdge] = Field(default_factory=list)
    llm_enhanced: bool = False
    summary: Dict[str, Any] = Field(default_factory=dict)


def _select_guided_diverse_targets(
    seed_topic: str,
    sig_seed: DomainSignature,
    swanson_pivots: List[SwansonBridge],
    wiki_links: Optional[List[str]] = None,
    max_results: int = 0,
) -> List[Dict[str, str]]:
    """
    Multi-lens candidate planner (NO artificial 5-result cap!):
    When max_results <= 0, gathers up to 14 strong, diverse candidates across
    ALL 5 thinking lenses (mechanism, math_iso, biomimicry, open_web, problem_fix).
    Never returns the seed topic's own discipline group.
    """
    seed_low = seed_topic.lower()
    seed_group = infer_domain_group(seed_topic)
    seed_fields_low = {f.lower() for f in sig_seed.top_fields}
    seed_tokens = set(re.findall(r"[a-zA-Z]{3,}", seed_low))
    mechs_seed = sig_seed.mechanism_scores
    top_seed_mids = [m for m, _ in sorted(mechs_seed.items(), key=lambda x: x[1], reverse=True)[:6]]

    pool: List[Dict[str, Any]] = []

    # 1. Guided high-precision priors (still searched live!)
    for t_domain, anchor in get_guided_targets(seed_topic):
        t_group = infer_domain_group(t_domain)
        if t_group == seed_group and seed_group != "general":
            continue
        pool.append({
            "domain": t_domain,
            "group": t_group if t_group != "general" else f"guided_{t_domain[:10]}",
            "channel": "guided",
            "lens": "mechanism",
            "anchor": anchor,
            "priority": 1.40,
        })

    # 2. Open-world Swanson ABC pivots
    for sw in swanson_pivots:
        tf = sw.target_field.strip()
        if not tf or tf.lower() in seed_fields_low or tf.lower() in seed_low:
            continue
        tf_group = infer_domain_group(tf)
        if tf_group == seed_group and seed_group != "general":
            continue
        pool.append({
            "domain": tf.lower(),
            "group": tf_group if tf_group != "general" else f"sw_{tf.lower()[:10]}",
            "channel": "swanson_abc",
            "lens": "open_web",
            "anchor": sw.b_term,
            "priority": 1.25,
        })

    # 3. Open-web Wikipedia related/outgoing concepts (balanced cap so open_web enriches without flooding)
    wiki_added = 0
    for lk in (wiki_links or []):
        if wiki_added >= 4:
            break
        lk_low = lk.lower().strip()
        if lk_low in seed_low or seed_low in lk_low or "(" in lk_low:
            continue
        lk_group = infer_domain_group(lk_low)
        if lk_group == seed_group and seed_group != "general":
            continue
        if len(lk_low.split()) > 4:
            continue
        if lk_group == "general":
            lk_group = f"web_{lk_low.split()[0][:10]}"
        anchor = MECHANISM_SEARCH_ANCHORS.get(top_seed_mids[0], "") if top_seed_mids else ""
        pool.append({
            "domain": lk_low,
            "group": lk_group,
            "channel": "wikipedia_link",
            "lens": "open_web",
            "anchor": anchor,
            "priority": 1.02 - (wiki_added * 0.03),
        })
        wiki_added += 1

    # 4. Expanded 54-domain multi-lens atlas
    for entry in EXPANDED_ATLAS:
        dname = entry["domain"]
        dlow = dname.lower()
        dgroup = entry["group"]
        dlens = entry.get("lens", "mechanism")
        if dlow in seed_low or seed_low in dlow:
            continue
        if dgroup == seed_group and seed_group != "general":
            continue
        dtokens = set(re.findall(r"[a-zA-Z]{3,}", dlow))
        if seed_tokens and dtokens and len(seed_tokens & dtokens) / max(1, len(seed_tokens | dtokens)) >= 0.34:
            continue

        cand_mechs = set(entry["mechanisms"])
        shared = [m for m in top_seed_mids if m in cand_mechs]
        if not shared and mechs_seed:
            continue
        if shared:
            best_mid = shared[0]
            anchor = MECHANISM_SEARCH_ANCHORS.get(best_mid, "")
            analogy = sum(mechs_seed.get(m, 0) for m in shared) / max(1.0, min(len(cand_mechs), 3))
            prio = min(1.05, analogy) + 0.10 * len(shared)
        else:
            # Fallback for sparse abstracts: still explore diverse lenses
            anchor = ""
            prio = 0.35
        pool.append({
            "domain": dname,
            "group": dgroup,
            "channel": "atlas",
            "lens": dlens,
            "anchor": anchor,
            "priority": prio,
        })

    pool.sort(key=lambda c: c["priority"], reverse=True)

    # Smart multi-lens diversity: first pass picks 1 per discipline group,
    # second pass fills remaining slots (up to cap) from distinct domains so
    # unlimited mode returns 10-14+ rich multi-lens possibilities!
    target_cap = 18 if max_results <= 0 else min(25, max_results + 3)
    picked: List[Dict[str, str]] = []
    group_counts: Dict[str, int] = {}
    used_domains: Set[str] = set()

    for max_per_group in (1, 2):
        for c in pool:
            if len(picked) >= target_cap:
                break
            if c["domain"] in used_domains:
                continue
            if group_counts.get(c["group"], 0) >= max_per_group:
                continue
            used_domains.add(c["domain"])
            group_counts[c["group"]] = group_counts.get(c["group"], 0) + 1
            picked.append({
                "domain": c["domain"],
                "group": c["group"],
                "channel": c["channel"],
                "lens": c.get("lens", "mechanism"),
                "anchor": c["anchor"],
            })

    return picked


async def _optional_llm_polish_cards(
    seed_topic: str,
    cards: List[PossibilityCard],
    llm_provider: Optional[str],
    llm_api_key: Optional[str],
) -> bool:
    if llm_provider and llm_provider.strip().lower() == "none":
        return False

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
            "overall_rating": c.opportunity_score,
        }
        for c in cards
    ]
    prompt = (
        f"You are a sharp scientific editor. A scientist entered ONE topic: '{seed_topic}'. "
        "Rewrite each interdisciplinary bridge with crisp, concrete, non-repetitive prose grounded strictly in the provided evidence. "
        'Return strict JSON: {"items": [{"id": str, "emergent_topic_name": str, "headline": str, "why_it_connects": str, "how_it_works": str, "what_it_could_become": str, "research_question": str}]}.\n'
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
            for field in ("emergent_topic_name", "headline", "why_it_connects", "how_it_works", "what_it_could_become", "research_question"):
                val = item.get(field)
                if isinstance(val, str) and val.strip():
                    setattr(card, field, val.strip())
            card.skeptic_verdict.llm_powered = True
        return True
    except Exception as e:
        logger.warning(f"Optional LLM polish skipped ({provider}): {e}")
        return False


class InterdisciplinaryRadar:
    """Rule-guided, multi-source single-topic discovery radar with live chain events."""

    def __init__(self):
        self.scout = DomainScoutAgent()
        self.evidencer = EvidenceNoveltyAgent()

    async def explore_stream(
        self,
        topic: str,
        max_results: int = 0,
        max_year: Optional[int] = None,
        llm_provider: Optional[str] = None,
        llm_api_key: Optional[str] = None,
    ) -> AsyncGenerator[Tuple[str, Any], None]:
        """
        Yields ("step", ChainStepEvent) live as each step runs, and finally
        ("result", TopicRadarResult) when complete.
        """
        seed = topic.strip()
        if not seed:
            raise ValueError("Research topic cannot be empty")

        chain: List[ChainStepEvent] = []

        def emit_done(step: ChainStepEvent) -> Tuple[str, ChainStepEvent]:
            chain.append(step)
            return ("step", step)

        # ── STEP 1: Decompose Seed Topic ───────────────────────────
        t0 = time.time()
        yield ("step", ChainStepEvent(step_id="analyze_seed", title=f'Understanding "{seed}"', status="running"))

        seed_res, seed_wiki = await asyncio.gather(
            guided_multi_source_search(seed, limit=14, max_year=max_year),
            fetch_wikipedia_summary(seed),
            return_exceptions=True,
        )
        if isinstance(seed_res, tuple):
            seed_papers, _, seed_sources = seed_res
        else:
            seed_papers, seed_sources = [], {"europepmc": 0, "arxiv": 0, "openalex": 0}
        wiki_data = seed_wiki if isinstance(seed_wiki, dict) else None

        sig_seed = build_domain_signature(seed, seed_papers)
        seed_claims = self.evidencer._extract_claims(seed_papers, seed)
        seed_limitations = [c.text for c in seed_claims if c.type in ("limitation", "future_work")][:5]

        src_summary = ", ".join(f"{k} {v}" for k, v in seed_sources.items() if v > 0) or "limited sources"
        step1_details = [
            f"Retrieved {len(seed_papers)} papers with abstracts ({src_summary})",
        ]
        if wiki_data:
            step1_details.append(f'Wikipedia context: "{wiki_data["title"]}"')
        if sig_seed.top_mechanisms:
            step1_details.append(f"Core mechanisms: {', '.join(sig_seed.top_mechanisms[:3])}")
        if seed_limitations:
            step1_details.append(f"Extracted {len(seed_limitations)} open limitation(s) from abstracts")

        yield emit_done(
            ChainStepEvent(
                step_id="analyze_seed",
                title=f'Understanding "{seed}"',
                status="done" if seed_papers else "warning",
                summary=f"{len(seed_papers)} papers · {len(sig_seed.top_mechanisms)} mechanisms · {len(seed_limitations)} limitations",
                details=step1_details,
                duration_ms=int((time.time() - t0) * 1000),
            )
        )

        # ── STEP 2: Plan Guided Cross-Domain Searches (5 Lenses) ───
        t1 = time.time()
        yield ("step", ChainStepEvent(step_id="plan_search", title="Planning multi-lens cross-domain searches", status="running"))

        swanson_res, wiki_links_res = await asyncio.gather(
            self.scout.discover_swanson_bridges(seed, sig_seed, max_year=max_year, limit=5),
            fetch_wikipedia_links(seed, limit=12),
            return_exceptions=True,
        )
        swanson_pivots = swanson_res if isinstance(swanson_res, list) else []
        wiki_links = wiki_links_res if isinstance(wiki_links_res, list) else []
        targets = _select_guided_diverse_targets(
            seed, sig_seed, swanson_pivots, wiki_links=wiki_links, max_results=max_results
        )

        lens_counts: Dict[str, int] = {}
        for t in targets:
            lens_counts[t.get("lens", "mechanism")] = lens_counts.get(t.get("lens", "mechanism"), 0) + 1
        lens_summary = ", ".join(f"{THINKING_LENSES.get(k, {}).get('label', k)} ({v})" for k, v in lens_counts.items())
        step2_details = [
            f"[{THINKING_LENSES.get(t.get('lens', 'mechanism'), {}).get('label', t.get('lens'))}] {t['domain'].title()} ({t['channel']}) — \"{t['domain']} {t['anchor'][:30]}\""
            for t in targets
        ]
        yield emit_done(
            ChainStepEvent(
                step_id="plan_search",
                title="Planning multi-lens cross-domain searches",
                status="done",
                summary=f"{len(targets)} fields across {len(lens_counts)} lenses" + (f" · {len(wiki_links)} Wiki links" if wiki_links else ""),
                details=[f"Lenses: {lens_summary}"] + step2_details,
                duration_ms=int((time.time() - t1) * 1000),
            )
        )

        # ── STEP 3: Guided Multi-Source Search ─────────────────────
        t2 = time.time()
        yield ("step", ChainStepEvent(step_id="guided_search", title="Searching distant literatures & Wikipedia", status="running"))

        sem = asyncio.Semaphore(4)
        fetched_bundles: List[Dict[str, Any]] = []

        async def _fetch_target(tgt: Dict[str, str]) -> Optional[Dict[str, Any]]:
            td = tgt["domain"]
            anchor = tgt.get("anchor", "")
            # Guided query uses mechanism anchor for high-precision papers!
            guided_q = f"{td} {anchor}".strip() if anchor else td
            async with sem:
                t_res, i_res, t_wiki, trend = await asyncio.gather(
                    guided_multi_source_search(guided_q, limit=10, max_year=max_year),
                    guided_multi_source_search(f"{seed} {td}", limit=5, max_year=max_year, prefer_epmc=True),
                    fetch_wikipedia_summary(td),
                    fetch_intersection_trend(f"{seed} {td}", max_year=max_year),
                    return_exceptions=True,
                )
                if isinstance(t_res, tuple):
                    t_papers, _, t_src = t_res
                else:
                    t_papers, t_src = [], {}
                # If anchored query returned too few, broaden once to the target field itself
                if len(t_papers) < 3 and anchor:
                    fb = await guided_multi_source_search(td, limit=8, max_year=max_year)
                    t_papers = (t_papers + fb[0])[:10]
                    t_src = fb[2]

                if isinstance(i_res, tuple):
                    i_papers, oa_inter_count, _ = i_res
                else:
                    i_papers, oa_inter_count = [], None

                return {
                    "target": tgt,
                    "query_used": guided_q,
                    "target_papers": t_papers,
                    "target_sources": t_src,
                    "inter_papers": i_papers,
                    "inter_count": oa_inter_count,  # None when OpenAlex didn't respond!
                    "wiki": t_wiki if isinstance(t_wiki, dict) else None,
                    "trend": trend if isinstance(trend, list) else [],
                }

        raw_bundles = await asyncio.gather(*[_fetch_target(t) for t in targets], return_exceptions=True)
        for b in raw_bundles:
            if isinstance(b, dict):
                fetched_bundles.append(b)

        total_t_papers = sum(len(b["target_papers"]) for b in fetched_bundles)
        wiki_hits = sum(1 for b in fetched_bundles if b["wiki"])
        step3_details = [
            f"{b['target']['domain'].title()}: {len(b['target_papers'])} papers"
            + (f", {b['inter_count']:,} OpenAlex A∩B" if b["inter_count"] is not None else ", count unverified")
            + (" · Wiki ✓" if b["wiki"] else "")
            for b in fetched_bundles
        ]
        yield emit_done(
            ChainStepEvent(
                step_id="guided_search",
                title="Searching distant literatures & Wikipedia",
                status="done" if total_t_papers else "warning",
                summary=f"{total_t_papers} target papers · {wiki_hits} Wikipedia summaries",
                details=step3_details,
                duration_ms=int((time.time() - t2) * 1000),
            )
        )

        # ── STEP 4: Apply Strict Rules, 5-Axis Rating & Prune ──────
        t3 = time.time()
        yield ("step", ChainStepEvent(step_id="score_and_prune", title="Scoring candidates & pruning weak matches", status="running"))

        seed_paper_mechs = {p.id: score_text_mechanisms(f"{p.title} {p.abstract}") for p in seed_papers}
        seed_ids = {p.id for p in seed_papers}
        seed_titles = {p.title.lower().strip() for p in seed_papers}

        candidate_cards: List[PossibilityCard] = []
        rejected: List[Dict[str, str]] = []
        used_names: Set[str] = set()
        used_templates: Set[str] = set()

        for bundle in fetched_bundles:
            tgt = bundle["target"]
            td = tgt["domain"]
            t_list = [
                p for p in bundle["target_papers"]
                if p.id not in seed_ids and p.title.lower().strip() not in seed_titles
            ]
            if not t_list:
                rejected.append({"domain": td, "reason": "No distinct real papers retrieved for target field."})
                continue

            sig_t = build_domain_signature(td, t_list)
            shared_cits = await find_shared_citations(seed_papers, t_list, max_results=4)

            ca = {c.lower() for c in sig_seed.top_concepts}
            cb = {c.lower() for c in sig_t.top_concepts}
            c_jac = len(ca & cb) / max(1, len(ca | cb)) if (ca or cb) else 0.0
            domain_distance = round(min(1.0, max(0.55, 1.0 - c_jac + 0.12)), 4)

            # Shared universal mechanisms
            t_paper_mechs = {p.id: score_text_mechanisms(f"{p.title} {p.abstract}") for p in t_list}
            mech_matches: List[MechanismMatch] = []
            for mid, meta in MECHANISMS.items():
                sa = sig_seed.mechanism_scores.get(mid, 0.0)
                sb = sig_t.mechanism_scores.get(mid, 0.0)
                if sa > 0 and sb > 0:
                    terms_a: Set[str] = set()
                    terms_b: Set[str] = set()
                    pa_ids, pb_ids = [], []
                    for p in seed_papers:
                        sc, mt = seed_paper_mechs[p.id]
                        if mid in sc:
                            pa_ids.append(p.id)
                            terms_a.update(mt.get(mid, []))
                    for p in t_list:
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

            # Best Seed Paper <-> Target Paper match
            stop_terms = _domain_stop_words(seed, td)
            docs_pair = [f"{p.title} {p.abstract}" for p in seed_papers] + [f"{p.title} {p.abstract}" for p in t_list]
            vecs_pair = compute_tfidf_vectors(docs_pair, extra_stop=stop_terms, use_bigrams=True, max_features=800)
            va = vecs_pair[: len(seed_papers)]
            vb = vecs_pair[len(seed_papers) :]

            best_score = -1.0
            best_pa = seed_papers[0] if seed_papers else None
            best_pb = t_list[0]
            best_sem = 0.0
            for i, pa in enumerate(seed_papers):
                sa_m = seed_paper_mechs[pa.id][0]
                for j, pb in enumerate(t_list):
                    sb_m = t_paper_mechs[pb.id][0]
                    shared_m = [m for m in sa_m if m in sb_m]
                    sem_score = sparse_cosine(va[i], vb[j]) if (i < len(va) and j < len(vb)) else 0.0
                    ms = sum(math.sqrt(sa_m[m] * sb_m[m]) for m in shared_m) / max(1.5, len(shared_m) * 0.7) if shared_m else 0.0
                    comb = 0.65 * min(1.0, ms) + 0.35 * min(1.0, sem_score * 2.5)
                    if comb > best_score:
                        best_score, best_pa, best_pb, best_sem = comb, pa, pb, sem_score

            # Hard quality gate! Reject pure generic buzzword overlap
            passed, gate_reason = is_bridge_specific_enough(mech_matches, best_sem)
            if not passed:
                rejected.append({"domain": td, "reason": gate_reason})
                continue

            # Honest intersection count (NEVER fake 0 on API 429!)
            raw_inter_count: Optional[int] = bundle["inter_count"]
            if raw_inter_count is not None:
                ws_novelty, maturity = _compute_white_space_novelty(raw_inter_count)
            else:
                ws_novelty, maturity = None, "unverified"

            # Limitation -> method check
            t_claims = self.evidencer._extract_claims(t_list, td)
            lim_pairs = self.evidencer._match_limitations_to_methods(seed_claims + t_claims, seed, td)

            # 5-axis auditable rating rubric
            dual_evidence = min(1.0, (len(seed_papers) / 10.0) * 0.3 + (len(t_list) / 8.0) * 0.3 + max(0.0, best_score) * 0.4)
            rating = compute_5_axis_rating(
                mechanism_matches=mech_matches,
                dual_paper_evidence=dual_evidence,
                domain_distance=domain_distance,
                white_space_novelty=ws_novelty,
                shared_citations_count=len(shared_cits),
                has_limitation_fix=bool(lim_pairs),
                wiki_context_hit=bool(bundle["wiki"]),
            )
            opp_score = rating["overall"]
            analogy_score = rating["mechanism_specificity"]

            # Unique non-repetitive emergent field name
            emergent_name = pick_unique_emergent_name(seed, td, mech_matches, used_names, used_templates)

            rosetta = build_deterministic_rosetta(seed, td, mech_matches[:4])
            verdict = evaluate_skeptic_deterministic(
                domain_a=seed,
                domain_b=td,
                domain_distance=domain_distance,
                analogy_score=analogy_score,
                intersection_count=raw_inter_count or 0,
                maturity_stage=maturity if maturity != "unverified" else "emerging",
                mechanism_matches=mech_matches,
                shared_citations=shared_cits,
                lim_method_pairs=lim_pairs,
                papers_a=seed_papers,
                papers_b=t_list,
            )

            top_m = mech_matches[0] if mech_matches else None
            if top_m:
                ta_spec = filter_specific_terms(top_m.matched_terms_a)[:3] or top_m.matched_terms_a[:3]
                tb_spec = filter_specific_terms(top_m.matched_terms_b)[:3] or top_m.matched_terms_b[:3]
                ta_str = ", ".join(ta_spec) or seed
                tb_str = ", ".join(tb_spec) or td
                why = f"Both '{seed}' ({ta_str}) and '{td}' ({tb_str}) rely on {top_m.label}."
                if shared_cits:
                    why += f" Backed by {len(shared_cits)} shared foundational citation(s)."
                how = (
                    f"Adapt {td}'s approach to {top_m.label.lower()} — e.g. principles from '{best_pb.title[:68]}' — "
                    f"into '{seed}' (guided query: \"{bundle['query_used']}\")."
                )
                if lim_pairs:
                    how += f" Direct bottleneck match: {lim_pairs[0].rationale}"
                inter_note = f"{raw_inter_count:,} OpenAlex works indexed together ({maturity})" if raw_inter_count is not None else "OpenAlex count unverified (API limit)"
                what_next = f"Could evolve into **{emergent_name}** — currently {inter_note}."
                rq = f"Can {td} methods for '{top_m.label}' ({tb_str}) unlock new capabilities in {seed} ({ta_str})?"
                apps = [f"{emergent_name} method or model", f"Cross-domain benchmark ({seed} × {td})", f"High-novelty paper direction"]
            else:
                why = f"Semantic analogy (cosine {best_sem:.2f}) connecting '{seed}' and '{td}' across distinct literatures."
                how = f"Test whether ideas in '{best_pb.title[:68]}' generalize to '{best_pa.title[:68]}'."
                what_next = f"Early-stage exploratory direction toward **{emergent_name}**."
                rq = f"Which concrete failure mode in {seed} mirrors a solved problem in {td}?"
                apps = [f"{emergent_name} scoping study"]

            top_ta = top_m.matched_terms_a[:3] if top_m else []
            top_tb = top_m.matched_terms_b[:3] if top_m else []
            lens_id = tgt.get("lens", "mechanism")
            candidate_cards.append(
                PossibilityCard(
                    id=f"poss_{hashlib.sha1(f'{seed.lower()}:{td.lower()}'.encode('utf-8')).hexdigest()[:8]}",
                    target_domain=td,
                    discipline_group=tgt["group"],
                    lens=lens_id,
                    lens_label=THINKING_LENSES.get(lens_id, {}).get("label", "Mechanism Analogy"),
                    source_channel=tgt["channel"],
                    search_query_used=bundle["query_used"],
                    emergent_topic_name=emergent_name,
                    headline=f"{seed.title()} × {td.title()} → {emergent_name}",
                    why_it_connects=why,
                    how_it_works=how,
                    what_it_could_become=what_next,
                    research_question=rq,
                    potential_applications=apps,
                    rating_breakdown=rating,
                    domain_distance=domain_distance,
                    analogy_score=analogy_score,
                    white_space_novelty=ws_novelty,
                    opportunity_score=opp_score,
                    existing_intersection_count=raw_inter_count,
                    maturity_stage=maturity,
                    shared_mechanisms=mech_matches[:4],
                    rosetta_stone=rosetta,
                    skeptic_verdict=verdict,
                    shared_citations=shared_cits,
                    intersection_trend=bundle["trend"],
                    wiki_context=bundle["wiki"],
                    seed_excerpt=_best_excerpt(best_pa.abstract or best_pa.title, top_ta) if best_pa else "",
                    seed_paper_title=best_pa.title if best_pa else "",
                    seed_paper_url=best_pa.url if best_pa else "",
                    target_excerpt=_best_excerpt(best_pb.abstract or best_pb.title, top_tb),
                    target_paper_title=best_pb.title,
                    target_paper_url=best_pb.url,
                    target_papers=t_list[:6],
                    intersection_papers=bundle["inter_papers"][:4],
                )
            )

        candidate_cards.sort(key=lambda c: c.opportunity_score, reverse=True)
        cards = candidate_cards if max_results <= 0 else candidate_cards[:max_results]

        step4_details = [f"Kept {len(cards)} verified diverse possibilities (top: {cards[0].emergent_topic_name} · {int(cards[0].opportunity_score * 100)}%)" if cards else "No candidates passed specificity rules"]
        for rej in rejected:
            step4_details.append(f"Rejected {rej['domain'].title()}: {rej['reason']}")

        yield emit_done(
            ChainStepEvent(
                step_id="score_and_prune",
                title="Scoring candidates & pruning weak matches",
                status="done" if cards else "warning",
                summary=f"Kept {len(cards)} · rejected {len(rejected)} weak hit(s)",
                details=step4_details,
                duration_ms=int((time.time() - t3) * 1000),
            )
        )

        # ── STEP 5: Synthesize & Optional LLM Polish ───────────────
        t4 = time.time()
        yield ("step", ChainStepEvent(step_id="audit_and_synthesize", title="Auditing evidence & building Rosetta Stone", status="running"))

        llm_enhanced = await _optional_llm_polish_cards(seed, cards, llm_provider, llm_api_key)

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
            top_mech_lbl = card.shared_mechanisms[0].label if card.shared_mechanisms else "Analogy"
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

        strong_cnt = sum(1 for c in cards if c.skeptic_verdict.verdict == "Strong Isomorphism")
        prom_cnt = sum(1 for c in cards if c.skeptic_verdict.verdict == "Promising — Needs Test")
        weak_cnt = sum(1 for c in cards if c.skeptic_verdict.verdict == "Weak Metaphor")

        yield emit_done(
            ChainStepEvent(
                step_id="audit_and_synthesize",
                title="Auditing evidence & building Rosetta Stone",
                status="done",
                summary=f"{strong_cnt} Strong · {prom_cnt} Promising · {weak_cnt} Weak" + (" · LLM-refined" if llm_enhanced else ""),
                details=[
                    f"Built {sum(len(c.rosetta_stone) for c in cards)} Rosetta Stone mapping rows",
                    f"Mapped {len(cards)} unique non-overlapping emerging fields",
                    "LLM prose refinement enabled" if llm_enhanced else "Deterministic mode (add Gemini/OpenAI key in Settings for deeper critique)",
                ],
                duration_ms=int((time.time() - t4) * 1000),
            )
        )

        summary = {
            "seed_topic": seed,
            "possibilities_found": len(cards),
            "rejected_count": len(rejected),
            "discipline_groups_covered": len({c.discipline_group for c in cards}),
            "strong_isomorphisms": strong_cnt,
            "promising_count": prom_cnt,
            "weak_count": weak_cnt,
            "shared_citations_total": sum(len(c.shared_citations) for c in cards),
            "max_year": max_year,
            "llm_enhanced": llm_enhanced,
        }

        yield (
            "result",
            TopicRadarResult(
                seed_topic=seed,
                seed_wiki=wiki_data,
                max_year=max_year,
                seed_signature=sig_seed,
                seed_limitations=seed_limitations,
                seed_papers=seed_papers[:8],
                possibilities=cards,
                rejected_candidates=rejected,
                swanson_pivots=swanson_pivots,
                execution_chain=chain,
                radar_nodes=nodes,
                radar_edges=edges,
                llm_enhanced=llm_enhanced,
                summary=summary,
            ),
        )

    async def explore(
        self,
        topic: str,
        max_results: int = 0,
        max_year: Optional[int] = None,
        llm_provider: Optional[str] = None,
        llm_api_key: Optional[str] = None,
    ) -> TopicRadarResult:
        final_result: Optional[TopicRadarResult] = None
        async for evt_type, payload in self.explore_stream(
            topic=topic,
            max_results=max_results,
            max_year=max_year,
            llm_provider=llm_provider,
            llm_api_key=llm_api_key,
        ):
            if evt_type == "result":
                final_result = payload
        if final_result is None:
            raise RuntimeError("Discovery stream ended without producing a result.")
        return final_result
