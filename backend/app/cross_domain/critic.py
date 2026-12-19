"""
Rosetta Stone & Skeptic/Critic Agent.

Works 100% deterministically with zero API key required, and upgrades cleanly
when the user supplies a Gemini or OpenAI API key (env or per-request header).
"""

import json
import logging
import os
import re
from typing import Any, Dict, List, Optional, Tuple

import httpx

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
    intersection_count: int,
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
        strengths.append(f"High genuine field separation ({domain_distance:.0%}) between {domain_a} and {domain_b}.")
        score += 0.15
    if shared_citations:
        strengths.append(
            f"{len(shared_citations)} shared foundational citation(s) mathematically link both literatures."
        )
        score += 0.20
    strong_mechs = [m for m in mechanism_matches if len(m.paper_a_ids) >= 2 and len(m.paper_b_ids) >= 2]
    if strong_mechs:
        strengths.append(
            f"{len(strong_mechs)} shared mechanism(s) supported by >=2 independent papers in BOTH fields."
        )
        score += 0.15
    if lim_method_pairs:
        strengths.append(
            f"{len(lim_method_pairs)} concrete limitation→method transfer candidate(s) extracted from real abstracts."
        )
        score += 0.10
    if maturity_stage in ("white-space", "emerging"):
        strengths.append(f"Intersection is still under-explored ({intersection_count:,} OpenAlex works — {maturity_stage}).")
        score += 0.08

    # Critiques / skepticism
    if len(papers_a) < 8 or len(papers_b) < 8:
        critiques.append("Small retrieved corpus on at least one side limits statistical confidence.")
        score -= 0.12
    if not shared_citations:
        critiques.append(
            "Zero shared foundational citations found in the sampled papers — this bridge could be conceptual rather than mathematically unified."
        )
        score -= 0.10
    if analogy_score < 0.35:
        critiques.append(
            f"Modest structural analogy score ({analogy_score:.0%}) — risk that the connection is only a surface metaphor."
        )
        score -= 0.15
    if maturity_stage == "saturated":
        critiques.append(
            f"Existing intersection is already heavily populated ({intersection_count:,} works) — look for a narrower sub-mechanism to stay novel."
        )
        score -= 0.15
    if not lim_method_pairs:
        critiques.append(
            "No direct limitation→method transfer pair was matched in abstracts; validate the practical pain point before investing."
        )
        score -= 0.06
    if not critiques:
        critiques.append(
            "Analogy still requires formal mathematical mapping and empirical benchmarking to prove causal transfer."
        )

    # Required validations
    validations.append(f"Build a formal variable-by-variable mapping between {domain_a} and {domain_b} models.")
    if intersection_count > 0:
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
    intersection_count: int,
    llm_provider: Optional[str] = None,
    llm_api_key: Optional[str] = None,
) -> Optional[Tuple[List[RosettaRow], SkepticVerdict]]:
    """
    Optional LLM upgrade for rich Rosetta Stone mappings + Skeptic Critique.
    Supports Gemini (GEMINI_API_KEY) and OpenAI (OPENAI_API_KEY) with zero
    hard dependency on vendor SDKs (pure httpx).
    """
    if llm_provider and llm_provider.strip().lower() == "none":
        return None

    gemini_key = (llm_api_key if llm_provider == "gemini" else None) or os.getenv("GEMINI_API_KEY")
    openai_key = (llm_api_key if llm_provider == "openai" else None) or os.getenv("OPENAI_API_KEY")

    provider = None
    api_key = None
    if llm_provider == "openai" and openai_key:
        provider, api_key = "openai", openai_key
    elif llm_provider == "gemini" and gemini_key:
        provider, api_key = "gemini", gemini_key
    elif gemini_key:
        provider, api_key = "gemini", gemini_key
    elif openai_key:
        provider, api_key = "openai", openai_key

    if not provider or not api_key:
        return None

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
        f"EVIDENCE:\n{json.dumps(context)}"
    )

    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            if provider == "gemini":
                url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent?key={api_key}"
                resp = await client.post(
                    url,
                    json={
                        "contents": [{"parts": [{"text": prompt}]}],
                        "generationConfig": {"responseMimeType": "application/json", "temperature": 0.2},
                    },
                )
                resp.raise_for_status()
                raw_text = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
            else:
                resp = await client.post(
                    "https://api.openai.com/v1/chat/completions",
                    headers={"Authorization": f"Bearer {api_key}"},
                    json={
                        "model": "gpt-4o-mini",
                        "temperature": 0.2,
                        "response_format": {"type": "json_object"},
                        "messages": [{"role": "user", "content": prompt}],
                    },
                )
                resp.raise_for_status()
                raw_text = resp.json()["choices"][0]["message"]["content"]

        # Strip markdown fences if present
        cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw_text.strip())
        parsed = json.loads(cleaned)
        rosetta = [RosettaRow(**r) for r in parsed.get("rosetta_stone", [])[:6]]
        sv_data = parsed.get("skeptic_verdict", {})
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
        intersection_count: int,
        maturity_stage: str,
        mechanism_matches: List[MechanismMatch],
        bridges: List[CrossDomainBridge],
        shared_citations: List[SharedCitation],
        lim_method_pairs: List[LimitationMethodPair],
        papers_a: List[Paper],
        papers_b: List[Paper],
        llm_provider: Optional[str] = None,
        llm_api_key: Optional[str] = None,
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
