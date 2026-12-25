"""
Single-topic Interdisciplinary Discovery Radar: runs the five discovery agents and
streams each step live.

  1. analyze_seed    fetch the topic's own papers
  2. frame_problem   Problem agent: what is the topic stuck on?
  3. plan_search     Field scouts: who already solves that?
  4. guided_search   parallel literature search across those fields
  5. score_and_prune evidence gate and scoring
  6. translate       Translator agent: concept-by-concept mapping
  7. predict         Predictor agent: the new field, an experiment, a falsifier
  8. skeptic         Skeptic agent: rejects or downgrades ideas

With a cutoff year only literature from that time is used (no Wikipedia, no modern hints).
"""

import asyncio
import hashlib
import logging
import math
import time
from typing import Any, AsyncGenerator, Dict, List, Literal, Optional, Set, Tuple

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
from app.cross_domain.atlas_expanded import THINKING_LENSES
from app.cross_domain.critic import build_deterministic_rosetta, evaluate_skeptic_deterministic
from app.cross_domain.discovery_agents import (
    FUNCTIONS,
    Basis,
    CardBrief,
    Channel,
    FieldTarget,
    Prediction,
    ProblemFrame,
    field_name,
    frame_problem,
    lower_verdict,
    on_field_papers,
    open_llm_session,
    predict,
    review,
    rule_prediction,
    scout_fields,
    solving_papers,
    translate,
)
from app.cross_domain.mechanisms import (
    MECHANISMS,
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
from app.cross_domain import reasoning
from app.cross_domain.rules import (
    compute_5_axis_rating,
    is_bridge_specific_enough,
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
    thoughts: List[reasoning.Thought] = Field(default_factory=list)
    basis: Optional[Basis] = None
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
    source_channel: Channel
    problem_solved: str = ""
    known_solution: str = ""
    prediction: Optional[Prediction] = None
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
    problem_frame: Optional[ProblemFrame] = None
    source_warnings: List[str] = Field(default_factory=list)
    agent_basis: Dict[str, Basis] = Field(default_factory=dict)
    summary: Dict[str, Any] = Field(default_factory=dict)


def card_id(seed: str, field: str) -> str:
    return "poss_" + hashlib.sha1(f"{seed.lower()}:{field.lower()}".encode("utf-8")).hexdigest()[:8]


class RunLimits(BaseModel):
    """Seconds. All but least_search and per_call count from the start of the run."""
    before_search: float  # the problem and scout agents stop here
    search: float  # fields still being searched are left out here
    least_search: float  # but the search always gets this long
    total: float  # the last agents stop here
    skeptic: float = 0  # but the translator and predictor leave the skeptic this long
    per_call: float  # longest wait for one AI answer


def run_limits() -> RunLimits:
    # The host stops a request at maxDuration in vercel.json, which must stay well above the total
    return RunLimits(before_search=45, search=65, least_search=25, total=130, skeptic=25, per_call=25)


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
        basis: Dict[str, Basis] = {}
        limits, started = run_limits(), time.monotonic()
        llm = open_llm_session(llm_provider, llm_api_key, budget_seconds=limits.total, per_call_seconds=limits.per_call)
        if llm:
            llm.stage_deadline = started + limits.before_search

        def emit_done(step: ChainStepEvent) -> Tuple[str, ChainStepEvent]:
            chain.append(step)
            return ("step", step)

        # ── STEP 1: Decompose Seed Topic ───────────────────────────
        t0 = time.time()
        yield ("step", ChainStepEvent(step_id="analyze_seed", title=f'Understanding "{seed}"', status="running"))

        seed_res, seed_wiki = await asyncio.gather(
            guided_multi_source_search(seed, limit=14, max_year=max_year),
            fetch_wikipedia_summary(seed) if not max_year else asyncio.sleep(0),
            return_exceptions=True,
        )
        if isinstance(seed_res, tuple):
            seed_papers, openalex_total, seed_sources = seed_res
        else:
            openalex_total = None
            seed_papers, seed_sources = [], {"europepmc": 0, "arxiv": 0, "openalex": 0}
        if max_year:
            seed_papers = [p for p in seed_papers if p.year is not None and p.year <= max_year]
        wiki_data = seed_wiki if isinstance(seed_wiki, dict) else None

        sig_seed = build_domain_signature(seed, seed_papers)
        seed_claims = self.evidencer._extract_claims(seed_papers, seed)
        seed_limitations = [c.text for c in seed_claims if c.type in ("limitation", "future_work")][:5]

        src_summary = ", ".join(f"{k} {v}" for k, v in seed_sources.items() if v > 0) or "limited sources"
        step1_details = [
            f"Retrieved {len(seed_papers)} papers ({src_summary})",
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
                thoughts=reasoning.reading(seed, seed_papers, sig_seed, seed_limitations, max_year),
                duration_ms=int((time.time() - t0) * 1000),
            )
        )

        # ── Problem agent ──────────────────────────────────────────
        t1 = time.time()
        yield ("step", ChainStepEvent(step_id="frame_problem", title="Problem agent: finding what the topic is stuck on", status="running"))
        # The bridges need only the topic's papers, so look them up while the problem agent thinks
        bridges_task = asyncio.create_task(self.scout.discover_swanson_bridges(seed, sig_seed, max_year=max_year, limit=5))
        frame = await frame_problem(seed, seed_papers, seed_limitations, sig_seed, max_year, llm)
        basis["problem"] = frame.basis
        yield emit_done(
            ChainStepEvent(
                step_id="frame_problem",
                title="Problem agent: finding what the topic is stuck on",
                status="done",
                summary=frame.needs[0].statement,
                details=[n.statement for n in frame.needs],
                thoughts=reasoning.framing(frame),
                basis=basis["problem"],
                duration_ms=int((time.time() - t1) * 1000),
            )
        )

        # ── Field scouts ───────────────────────────────────────────
        t1 = time.time()
        yield ("step", ChainStepEvent(step_id="plan_search", title="Field scouts: choosing who may already solve it", status="running"))

        swanson_res, wiki_links_res = await asyncio.gather(
            bridges_task,
            fetch_wikipedia_links(seed, limit=12) if not max_year else asyncio.sleep(0, result=[]),
            return_exceptions=True,
        )
        swanson_pivots = swanson_res if isinstance(swanson_res, list) else []
        wiki_links = wiki_links_res if isinstance(wiki_links_res, list) else []
        limit = 16 if max_results <= 0 else min(25, max_results + 3)
        targets = await scout_fields(seed, frame, swanson_pivots, wiki_links, limit, max_year, llm)
        basis["scout"] = "llm" if any(t.channel == "llm_scout" for t in targets) else "rules"
        yield emit_done(
            ChainStepEvent(
                step_id="plan_search",
                title="Field scouts: choosing who may already solve it",
                status="done" if targets else "warning",
                summary=f"{len(targets)} fields across {len({t.group for t in targets})} disciplines",
                details=[f"{t.field.title()}: {t.known_solution or FUNCTIONS[t.function]['ask']}" for t in targets],
                thoughts=reasoning.scouting(targets),
                basis=basis["scout"],
                duration_ms=int((time.time() - t1) * 1000),
            )
        )

        # ── STEP 3: Guided Multi-Source Search ─────────────────────
        t2 = time.time()
        yield ("step", ChainStepEvent(step_id="guided_search", title="Searching every field in parallel", status="running"))

        sem = asyncio.Semaphore(6)
        search_ends = max(started + limits.search, time.monotonic() + limits.least_search)
        fetched_bundles: List[Dict[str, Any]] = []

        async def _fetch_target(tgt: FieldTarget) -> Optional[Dict[str, Any]]:
            td = tgt.field
            guided_q = tgt.query
            async with sem:
                t_res, i_res, t_wiki = await asyncio.gather(
                    guided_multi_source_search(guided_q, limit=10, max_year=max_year, use_crossref=False),
                    guided_multi_source_search(f"{seed} {td}", limit=5, max_year=max_year, use_crossref=False),
                    fetch_wikipedia_summary(td) if not max_year else asyncio.sleep(0),
                    return_exceptions=True,
                )
                if isinstance(t_res, tuple):
                    t_papers, _, t_src = t_res
                else:
                    t_papers, t_src = [], {}
                # Look wider once if too few of the papers are about this field and what it solves.
                # Crossref is slow and allows few requests, so only fields that need it wait for it.
                if len(solving_papers(tgt.function, on_field_papers(tgt, t_papers, max_year), seed)) < 2:
                    try:
                        fb = await asyncio.wait_for(
                            guided_multi_source_search(field_name(td, max_year), limit=20, max_year=max_year),
                            timeout=max(0.0, search_ends - time.monotonic() - 0.2),
                        )
                    except TimeoutError:
                        pass  # keep what the first search found
                    else:
                        known_ids = {p.id for p in t_papers}
                        t_papers = t_papers + [p for p in fb[0] if p.id not in known_ids]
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
                }

        # Report each field as soon as its papers arrive, so the wait shows real work
        search_thoughts: List[reasoning.Thought] = []
        tasks = [asyncio.create_task(_fetch_target(t)) for t in targets]
        try:
            for finished in asyncio.as_completed(tasks, timeout=max(0.0, search_ends - time.monotonic())):
                try:
                    b = await finished
                except TimeoutError:
                    break
                except Exception as e:
                    logger.warning(f"A field search failed: {e}")
                    continue
                search_thoughts.append(reasoning.searched(b["target"], b["query_used"], b["target_papers"], b["inter_count"]))
                yield ("step", ChainStepEvent(
                    step_id="guided_search", title="Searching every field in parallel", status="running",
                    summary=f"{len(search_thoughts)} of {len(targets)} fields searched", thoughts=list(search_thoughts),
                ))
        finally:
            for task in tasks:
                task.cancel()
        # Back in the scouts' order, so ties in the ranking do not depend on network speed
        fetched_bundles += [t.result() for t in tasks if t.done() and not t.cancelled() and not t.exception()]
        searched_fields = {b["target"].field for b in fetched_bundles}

        total_t_papers = sum(len(b["target_papers"]) for b in fetched_bundles)
        wiki_hits = sum(1 for b in fetched_bundles if b["wiki"])
        step3_details = [
            f"{b['target'].field.title()}: {len(b['target_papers'])} papers"
            + (f", {b['inter_count']:,} OpenAlex A∩B" if b["inter_count"] is not None else ", count unverified")
            + (" · Wiki ✓" if b["wiki"] else "")
            for b in fetched_bundles
        ]
        yield emit_done(
            ChainStepEvent(
                step_id="guided_search",
                title="Searching every field in parallel",
                status="done" if total_t_papers else "warning",
                summary=f"{total_t_papers} target papers · {wiki_hits} Wikipedia summaries",
                details=step3_details,
                thoughts=search_thoughts or [reasoning.Thought(kind="noticed", text="No search came back.")],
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
        rejected: List[Dict[str, str]] = [
            {"domain": t.field, "reason": "Its search did not finish in time, so it was not judged."}
            for t in targets if t.field not in searched_fields
        ]
        keep_thoughts: Dict[str, reasoning.Thought] = {}
        questions: Dict[str, str] = {}

        for bundle in fetched_bundles:
            tgt = bundle["target"]
            td = tgt.field
            t_list = [
                p for p in on_field_papers(tgt, bundle["target_papers"], max_year)
                if p.id not in seed_ids and p.title.lower().strip() not in seed_titles
            ]
            if not t_list:
                rejected.append({"domain": td, "reason": f"None of the papers found are really about {td}."})
                continue

            evidence = solving_papers(tgt.function, t_list, seed)
            if not evidence:
                rejected.append({"domain": td, "reason": f"Its papers do not address: {FUNCTIONS[tgt.function]['ask']}"})
                continue
            # Lead with the papers that show the solution
            evidence_ids = {p.id for p in evidence}
            t_list = evidence + [p for p in t_list if p.id not in evidence_ids]
            need = next((n.statement for n in frame.needs if n.function == tgt.function), frame.needs[0].statement)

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
            # Two papers that address the need itself are better evidence than shared vocabulary
            if not passed and len(evidence) < 2:
                rejected.append({"domain": td, "reason": gate_reason})
                continue

            # Honest intersection count (NEVER fake 0 on API 429!)
            raw_inter_count: Optional[int] = bundle["inter_count"]
            ws_novelty, maturity = _compute_white_space_novelty(raw_inter_count)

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
            # Meeting the need counts most; the older rubric checks the evidence around it
            problem_fit = tgt.fit * (0.5 + 0.5 * min(1.0, len(evidence) / 4))
            rating["problem_fit"] = round(problem_fit, 3)
            rating["overall"] = round(0.55 * problem_fit + 0.45 * rating["overall"], 3)
            opp_score = rating["overall"]
            analogy_score = rating["mechanism_specificity"]

            suggestion = rule_prediction(seed, td, need, evidence)
            rosetta = build_deterministic_rosetta(seed, td, mech_matches[:4])
            verdict = evaluate_skeptic_deterministic(
                domain_a=seed,
                domain_b=td,
                domain_distance=domain_distance,
                analogy_score=analogy_score,
                intersection_count=raw_inter_count,
                maturity_stage=maturity,
                mechanism_matches=mech_matches,
                shared_citations=shared_cits,
                lim_method_pairs=lim_pairs,
                papers_a=seed_papers,
                papers_b=t_list,
            )

            top_m = mech_matches[0] if mech_matches else None
            why = f"{seed[:1].upper()}{seed[1:]} needs an answer to: {need} "
            why += tgt.known_solution or f"Researchers in {td} study exactly that."
            if shared_cits:
                why += f" Both fields also cite {len(shared_cits)} of the same work(s)."
            how = f"Start from '{evidence[0].title}' ({evidence[0].year or 'year unknown'}) and carry its mechanism into {seed}."
            if lim_pairs:
                how += f" Direct bottleneck match: {lim_pairs[0].rationale}"

            top_ta = top_m.matched_terms_a[:3] if top_m else []
            top_tb = top_m.matched_terms_b[:3] if top_m else []
            lens_id = tgt.lens
            questions[card_id(seed, td)] = FUNCTIONS[tgt.function]["ask"]
            keep_thoughts[td] = reasoning.kept(tgt, need, evidence, len(t_list), opp_score)
            candidate_cards.append(
                PossibilityCard(
                    id=card_id(seed, td),
                    target_domain=td,
                    discipline_group=tgt.group,
                    lens=lens_id,
                    lens_label=THINKING_LENSES.get(lens_id, {}).get("label", "Mechanism Analogy"),
                    source_channel=tgt.channel,
                    problem_solved=need,
                    known_solution=tgt.known_solution,
                    prediction=suggestion,
                    search_query_used=bundle["query_used"],
                    emergent_topic_name=suggestion.new_field,
                    headline=f"{seed.title()} × {td.title()}",
                    why_it_connects=why,
                    how_it_works=how,
                    what_it_could_become=suggestion.prediction,
                    research_question=f"Can the way {td} answers this improve {seed}: {need}",
                    potential_applications=[suggestion.first_experiment],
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

        step4_details = [f"Kept {len(cards)} verified diverse possibilities (top: {cards[0].emergent_topic_name} · {int(cards[0].opportunity_score * 100)}%)" if cards else "No candidate had enough evidence"]
        for rej in rejected:
            step4_details.append(f"Rejected {rej['domain'].title()}: {rej['reason']}")

        # Only for the ideas shown: without a key, OpenAlex allows about 100 searches a day
        trends_task = asyncio.gather(
            *(asyncio.wait_for(fetch_intersection_trend(f"{seed} {c.target_domain}", max_year=max_year), 10) for c in cards),
            return_exceptions=True,
        )
        trend_cards = list(cards)

        yield emit_done(
            ChainStepEvent(
                step_id="score_and_prune",
                title="Scoring candidates & pruning weak matches",
                status="done" if cards else "warning",
                summary=f"Kept {len(cards)} · rejected {len(rejected)} weak hit(s)",
                details=step4_details,
                thoughts=[keep_thoughts[c.target_domain] for c in cards]
                + [reasoning.ruled_out(r["domain"], r["reason"]) for r in rejected],
                duration_ms=int((time.time() - t3) * 1000),
            )
        )

        # ── Translator, Predictor, Skeptic ─────────────────────────
        seed_ids_cited = {p.id for p in seed_papers[:2]}
        briefs = [
            CardBrief(
                id=c.id, field=c.target_domain, problem=c.problem_solved, question=questions[c.id], known_solution=c.known_solution,
                seed_ids=seed_ids_cited, target_ids={p.id for p in c.target_papers[:4]},
                papers=c.target_papers[:4] + seed_papers[:2],
            )
            for c in cards[:8]
        ]
        by_id = {c.id: c for c in cards}

        if llm:
            llm.stage_deadline = started + limits.total - limits.skeptic
        t4 = time.time()
        title = "Translator agent: mapping concepts between fields"
        yield ("step", ChainStepEvent(step_id="translate", title=title, status="running"))
        # Both only need the evidence, so they work at the same time
        translation_task = asyncio.create_task(translate(seed, briefs, max_year, llm))
        prediction_task = asyncio.create_task(predict(seed, briefs, max_year, llm))
        translations = await translation_task
        basis["translator"] = "llm" if translations else "rules"
        for cid, rows in translations.items():
            by_id[cid].rosetta_stone = rows
        yield emit_done(
            ChainStepEvent(
                step_id="translate", title=title, status="done",
                summary=f"{sum(len(c.rosetta_stone) for c in cards)} concept mappings",
                details=[f"{r.concept_b} = {r.concept_a}" for rows in translations.values() for r in rows][:12],
                thoughts=reasoning.translating(cards[:8], bool(translations)),
                basis=basis["translator"],
                duration_ms=int((time.time() - t4) * 1000),
            )
        )

        t4 = time.time()
        title = "Predictor agent: imagining the new field"
        yield ("step", ChainStepEvent(step_id="predict", title=title, status="running"))
        predictions = await prediction_task
        basis["predictor"] = "llm" if predictions else "rules"
        for cid, made in predictions.items():
            card = by_id[cid]
            card.prediction = made
            card.emergent_topic_name = made.new_field
            card.what_it_could_become = made.prediction
            card.potential_applications = [made.first_experiment]
        if predictions:
            summary = f"{len(predictions)} predictions"
        elif llm:
            summary = "The AI did not give a usable answer, so these are rule-based suggestions"
        else:
            summary = "Rule-based suggestions (add an AI key for predictions)"
        yield emit_done(
            ChainStepEvent(
                step_id="predict", title=title, status="done",
                summary=summary,
                details=[f"{c.target_domain.title()}: {c.emergent_topic_name}" for c in cards],
                thoughts=reasoning.predicting(cards),
                basis=basis["predictor"],
                duration_ms=int((time.time() - t4) * 1000),
            )
        )

        t4 = time.time()
        title = "Skeptic agent: trying to break each idea"
        yield ("step", ChainStepEvent(step_id="skeptic", title=title, status="running"))
        if llm:
            llm.stage_deadline = None
        reviews = await review(seed, briefs, predictions, max_year, llm)
        basis["skeptic"] = "llm" if reviews else "rules"
        thrown_out: List[str] = []
        thrown_reasons: Dict[str, str] = {}
        for cid, rev in reviews.items():
            card = by_id[cid]
            if not rev.keep:
                reason = "; ".join(rev.problems) or "Evidence too thin"
                rejected.append({"domain": card.target_domain, "reason": f"Skeptic: {reason}"})
                thrown_reasons[card.target_domain] = reason
                thrown_out.append(f"Rejected {card.target_domain.title()}: {reason}")
                continue
            verdict = card.skeptic_verdict
            verdict.verdict = lower_verdict(verdict.verdict, rev.verdict)
            verdict.critiques = rev.problems + verdict.critiques
            verdict.llm_powered = True
        cards = [c for c in cards if c.id not in reviews or reviews[c.id].keep]
        verdicts = [c.skeptic_verdict.verdict for c in cards]
        strong_cnt = verdicts.count("Strong Isomorphism")
        prom_cnt = verdicts.count("Promising — Needs Test")
        weak_cnt = verdicts.count("Weak Metaphor")
        yield emit_done(
            ChainStepEvent(
                step_id="skeptic", title=title, status="done" if cards else "warning",
                summary=f"{strong_cnt} strong · {prom_cnt} promising · {weak_cnt} weak",
                details=thrown_out + [f"{c.target_domain.title()}: {c.skeptic_verdict.verdict}" for c in cards],
                thoughts=reasoning.doubting(cards, thrown_reasons),
                basis=basis["skeptic"],
                duration_ms=int((time.time() - t4) * 1000),
            )
        )
        for card, trend in zip(trend_cards, await trends_task):
            card.intersection_trend = trend if isinstance(trend, list) else []
        llm_enhanced = "llm" in basis.values()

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
            top_mech_lbl = card.shared_mechanisms[0].label if card.shared_mechanisms else card.lens_label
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
                problem_frame=frame,
                agent_basis=basis,
                source_warnings=([
                    "OpenAlex did not answer, most likely because its free daily limit is used up. "
                    "Results come from the other sources, and counts of existing work are unknown."
                ] if openalex_total is None else []) + (
                    [f"The AI could not do every step, so some are rule-based. {llm.trouble}"] if getattr(llm, "trouble", None) else []
                ),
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
