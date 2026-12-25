"""
Rosetta Stone & Skeptic/Critic Agent.

Works 100% deterministically with zero API key required, and upgrades cleanly
when the user supplies a Gemini or OpenAI API key (env or per-request header).
"""

import json
import logging
from typing import Any, Dict, List, Optional, Tuple

from app.cross_domain.llm_access import complete_json, resolve_llm
from app.cross_domain.year_limit import after_cutoff, historian_prompt, later_ideas, lines_after_cutoff, year_rule
from app.cross_domain.models import (
    CrossDomainBridge,
    LimitationMethodPair,
    MechanismMatch,
    RosettaRow,
    SharedCitation,
    SkepticVerdict,
)
from app.research.models import Paper

logger = logging.getLogger(__name__)


# Concrete failure-mode warnings for each universal mechanism so even the
# deterministic Rosetta Stone honestly calls out WHERE an analogy breaks.
_BREAK_WARNINGS: Dict[str, str] = {
    "adaptive_plasticity": "Physical/biological updates are local, noisy, and continuous; computational updates often assume global synchronized gradients and exact arithmetic.",
    "signal_propagation": "Biological or urban signals suffer physical delays, attenuation, and capacity limits that idealized graph message passing ignores.",
    "sparse_representation": "Over-aggressive sparsity drops rare edge cases that may be safety-critical in the target field.",
    "feedback_homeostasis": "Feedback gains tuned for one timescale can trigger instability or oscillation if the target domain has longer lag.",
    "attention_gating": "Aggressive filtering risks suppressing weak early warning signals that turn out to be decisive.",
    "network_topology": "Two networks with identical topology can behave completely differently if edge weights, directionality, or nonlinear node dynamics differ.",
    "decentralized_swarm": "Decentralized rules often lack worst-case safety guarantees, interpretability, or fast convergence under adversarial conditions.",
    "stochastic_optimization": "Noisy search works well in cheap simulations, but physical or clinical evaluations cannot tolerate thousands of failed trials.",
    "oscillation_sync": "Phase-coupling assumptions break down when components operate at incommensurate frequencies or lose coherence under damping.",
    "immune_anomaly": "False positives in safety-critical target systems can cause costly lockouts or autoimmune-like self-disruption.",
    "diffusion_transport": "Conservation laws in physical flow often do not hold for information, risk, or belief propagation.",
    "phase_criticality": "Estimating proximity to a tipping point requires long, stationary time series rarely available in real-world target domains.",
    "bayesian_inference": "Posterior updates become fragile when priors are misspecified or unmodeled confounders shift the data distribution.",
    "error_redundancy": "Redundancy improves resilience but carries steep energy, latency, or cost overhead in resource-constrained systems.",
    "memory_retrieval": "Associative recall degrades under catastrophic interference when new regimes overwrite older patterns.",
    "hierarchical_multiscale": "Emergent macro-properties may not decompose cleanly into independent lower-scale modules.",
    "game_incentives": "Equilibrium predictions assume rational utility-maximizing agents, which breaks when participants have bounded rationality or hidden constraints.",
    "energy_thermodynamics": "Metabolic/thermodynamic optimality rarely accounts for institutional, regulatory, or human usability constraints.",
    "self_assembly": "Self-assembly relies on finely tuned boundary conditions that are hard to reproduce at industrial scale.",
    "causal_intervention": "Interventions valid in controlled lab environments can fail when hidden feedback loops exist in the wild.",
}


def build_deterministic_rosetta(
    domain_a: str,
    domain_b: str,
    mechanism_matches: List[MechanismMatch],
) -> List[RosettaRow]:
    rows: List[RosettaRow] = []
    for m in mechanism_matches[:6]:
        ta = ", ".join(m.matched_terms_a[:3]) or f"{domain_a} structure"
        tb = ", ".join(m.matched_terms_b[:3]) or f"{domain_b} structure"
        rows.append(
            RosettaRow(
                mechanism=m.label,
                concept_a=ta,
                concept_b=tb,
                analogy_mapping=(
                    f"Both {domain_a} ({ta}) and {domain_b} ({tb}) implement {m.label.lower()}: "
                    f"{m.description}"
                ),
                where_it_breaks=_BREAK_WARNINGS.get(
                    m.mechanism_id,
                    "Verify whether boundary conditions, noise models, and timescales match before transferring methods directly.",
                ),
            )
        )
    return rows


def evaluate_skeptic_deterministic(
    domain_a: str,
    domain_b: str,
    domain_distance: float,
    analogy_score: float,
    intersection_count: Optional[int],
    maturity_stage: str,
    mechanism_matches: List[MechanismMatch],
    shared_citations: List[SharedCitation],
    lim_method_pairs: List[LimitationMethodPair],
    papers_a: List[Paper],
    papers_b: List[Paper],
) -> SkepticVerdict:
    critiques: List[str] = []
    strengths: List[str] = []
    validations: List[str] = []
    score = 0.40

    # Strengths
    if domain_distance >= 0.80:
        strengths.append(f"{domain_b[:1].upper()}{domain_b[1:]} is far from {domain_a}, so people in your field may not have looked there.")
        score += 0.15
    if shared_citations:
        strengths.append(
            f"Papers in both fields cite {len(shared_citations)} of the same earlier works."
        )
        score += 0.20
    strong_mechs = [m for m in mechanism_matches if len(m.paper_a_ids) >= 2 and len(m.paper_b_ids) >= 2]
    if strong_mechs:
        strengths.append(
            f"{len(strong_mechs)} shared mechanism(s) appear in at least two papers on each side."
        )
        score += 0.15
    if lim_method_pairs:
        strengths.append(
            f"{len(lim_method_pairs)} abstract(s) name a limit that a method in the other field addresses."
        )
        score += 0.10
    if maturity_stage in ("white-space", "emerging"):
        strengths.append(f"Few people work on both fields together ({intersection_count:,} papers).")
        score += 0.08

    # Critiques / skepticism
    if len(papers_a) < 8 or len(papers_b) < 8:
        critiques.append("I found fewer than eight papers on one side, which is thin.")
        score -= 0.12
    if not shared_citations:
        critiques.append(
            "None of the papers I sampled cite the same earlier work, so the link may be only an idea so far."
        )
        score -= 0.10
    if analogy_score < 0.35:
        critiques.append(
            f"The two sets of papers share little mechanism ({analogy_score:.0%}), so the likeness may be only on the surface."
        )
        score -= 0.15
    if maturity_stage == "saturated":
        critiques.append(
            f"Many people already work here ({intersection_count:,} papers), so look for a narrower question."
        )
        score -= 0.15
    if intersection_count is None:
        critiques.append(
            "OpenAlex did not answer, so I cannot tell whether this is new."
        )
    if not lim_method_pairs:
        critiques.append(
            "No abstract names a limit that the other field clearly fixes. Check the need is real before investing time."
        )
        score -= 0.06
    if not critiques:
        critiques.append(
            "Analogy still requires formal mathematical mapping and empirical benchmarking to prove causal transfer."
        )

    # Required validations
    validations.append(f"Build a formal variable-by-variable mapping between {domain_a} and {domain_b} models.")
    if intersection_count is None:
        validations.append("Search the literature for existing A∩B papers before claiming this direction is new.")
    elif intersection_count > 0:
        validations.append(
            f"Audit the top {min(20, intersection_count)} existing A∩B papers to confirm your exact hypothesis isn't already published."
        )
    validations.append(
        "Design a minimal ablation benchmark testing whether importing the target mechanism actually beats a native baseline."
    )

    rigor_score = round(max(0.1, min(0.96, score)), 2)
    if rigor_score >= 0.72 and analogy_score >= 0.40:
        verdict = "Strong Isomorphism"
    elif rigor_score >= 0.48:
        verdict = "Promising — Needs Test"
    else:
        verdict = "Weak Metaphor"

    return SkepticVerdict(
        verdict=verdict,
        rigor_score=rigor_score,
        critiques=critiques,
        strengths=strengths,
        required_validations=validations,
        llm_powered=False,
    )


async def _try_llm_enhance(
    domain_a: str,
    domain_b: str,
    mechanism_matches: List[MechanismMatch],
    bridges: List[CrossDomainBridge],
    shared_citations: List[SharedCitation],
    intersection_count: Optional[int],
    llm_provider: Optional[str] = None,
    llm_api_key: Optional[str] = None,
    max_year: Optional[int] = None,
) -> Optional[Tuple[List[RosettaRow], SkepticVerdict]]:
    """
    Optional LLM upgrade for rich Rosetta Stone mappings + Skeptic Critique.
    Supports Gemini and OpenAI; see llm_access for which key is used.
    """
    llm = resolve_llm(llm_provider, llm_api_key)
    if llm is None:
        return None
    provider, api_key = llm

    context = {
        "domain_a": domain_a,
        "domain_b": domain_b,
        "existing_intersection_count": intersection_count,
        "mechanisms": [
            {"label": m.label, "terms_a": m.matched_terms_a[:4], "terms_b": m.matched_terms_b[:4]}
            for m in mechanism_matches[:5]
        ],
        "top_bridges": [
            {"a": b.source_title, "b": b.target_title, "why": b.explanation}
            for b in bridges[:4]
        ],
        "shared_citations": [c.title for c in shared_citations[:5]],
    }

    prompt = (
        "You are a rigorous scientific discovery critic analyzing a cross-domain analogy. "
        "Using ONLY the evidence JSON below, return strict JSON with keys:\n"
        '  "rosetta_stone": [{"mechanism": str, "concept_a": str, "concept_b": str, "analogy_mapping": str, "where_it_breaks": str}],\n'
        '  "skeptic_verdict": {"verdict": "Strong Isomorphism"|"Promising — Needs Test"|"Weak Metaphor", '
        '"rigor_score": float(0-1), "critiques": [str], "strengths": [str], "required_validations": [str]}.\n'
        "Be intellectually honest: explicitly highlight where the analogy breaks down.\n"
        f"{year_rule(max_year)}EVIDENCE:\n{json.dumps(context)}"
    )

    try:
        parsed = await complete_json(provider, api_key, prompt)

        def of_the_period(lines: List[str]) -> List[str]:
            return [line for line in lines if not later_ideas(line, max_year, domain_a, domain_b)]

        rows = [r for r in parsed.get("rosetta_stone", [])[:6] if not after_cutoff(r, max_year, domain_a, domain_b)]
        sv_data = parsed.get("skeptic_verdict", {})
        if max_year:
            parts = ("critiques", "strengths", "required_validations")
            remarks = [(part, text) for part in parts for text in of_the_period(sv_data.get(part, []))]
            check = historian_prompt([*rows, *({part: text} for part, text in remarks)], max_year, f"{domain_a}' or '{domain_b}")
            later = lines_after_cutoff(await complete_json(provider, api_key, check), max_year)
            if later is None:
                raise ValueError("nothing could check the answer for later ideas")
            remarks = [remark for i, remark in enumerate(remarks, start=len(rows)) if i not in later]
            for part in parts:
                sv_data[part] = [text for name, text in remarks if name == part]
            rows = [r for i, r in enumerate(rows) if i not in later]
        rosetta = [RosettaRow(**r) for r in rows]
        verdict = SkepticVerdict(
            verdict=sv_data.get("verdict", "Promising — Needs Test"),
            rigor_score=max(0.1, min(0.99, float(sv_data.get("rigor_score", 0.6)))),
            critiques=sv_data.get("critiques", []),
            strengths=sv_data.get("strengths", []),
            required_validations=sv_data.get("required_validations", []),
            llm_powered=True,
        )
        return rosetta, verdict
    except Exception as e:
        logger.warning(f"Optional LLM enhancement skipped ({provider}): {e}")
        return None


class SkepticCriticAgent:
    """Agent 6: Builds the Rosetta Stone mapping and critically audits the bridge."""

    async def evaluate(
        self,
        domain_a: str,
        domain_b: str,
        domain_distance: float,
        analogy_score: float,
        intersection_count: Optional[int],
        maturity_stage: str,
        mechanism_matches: List[MechanismMatch],
        bridges: List[CrossDomainBridge],
        shared_citations: List[SharedCitation],
        lim_method_pairs: List[LimitationMethodPair],
        papers_a: List[Paper],
        papers_b: List[Paper],
        llm_provider: Optional[str] = None,
        llm_api_key: Optional[str] = None,
        max_year: Optional[int] = None,
    ) -> Tuple[List[RosettaRow], SkepticVerdict, bool]:
        llm_res = await _try_llm_enhance(
            domain_a=domain_a,
            domain_b=domain_b,
            mechanism_matches=mechanism_matches,
            bridges=bridges,
            shared_citations=shared_citations,
            intersection_count=intersection_count,
            llm_provider=llm_provider,
            llm_api_key=llm_api_key,
            max_year=max_year,
        )
        if llm_res:
            rosetta, verdict = llm_res
            return rosetta, verdict, True

        rosetta = build_deterministic_rosetta(domain_a, domain_b, mechanism_matches)
        verdict = evaluate_skeptic_deterministic(
            domain_a=domain_a,
            domain_b=domain_b,
            domain_distance=domain_distance,
            analogy_score=analogy_score,
            intersection_count=intersection_count,
            maturity_stage=maturity_stage,
            mechanism_matches=mechanism_matches,
            shared_citations=shared_citations,
            lim_method_pairs=lim_method_pairs,
            papers_a=papers_a,
            papers_b=papers_b,
        )
        return rosetta, verdict, False
