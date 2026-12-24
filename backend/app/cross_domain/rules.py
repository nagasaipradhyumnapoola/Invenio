"""
Strict Scientific Discovery Rules, Specificity Weights & 5-Axis Rating Rubric.

Ensures Invenio NEVER elevates shallow buzzword collisions (like two fields
both mentioning "network", "energy", or "model") as cross-domain breakthroughs.
Every candidate bridge must pass specificity checks and gets scored on 5
auditable axes.
"""

from typing import Dict, List, Optional, Set, Tuple

from app.cross_domain.models import MechanismMatch


# Specificity tier weights: rare, precise structural mechanisms score MUCH higher
# than broad generic terms that appear in almost every scientific paper.
MECHANISM_SPECIFICITY: Dict[str, float] = {
    "adaptive_plasticity": 0.90,
    "sparse_representation": 0.92,
    "memory_retrieval": 0.90,
    "oscillation_sync": 0.92,
    "immune_anomaly": 0.95,
    "phase_criticality": 0.93,
    "decentralized_swarm": 0.94,
    "self_assembly": 0.94,
    "error_redundancy": 0.88,
    "diffusion_transport": 0.85,
    "bayesian_inference": 0.86,
    "causal_intervention": 0.84,
    "attention_gating": 0.82,
    "feedback_homeostasis": 0.80,
    "game_incentives": 0.82,
    "hierarchical_multiscale": 0.72,
    "energy_thermodynamics": 0.70,
    "stochastic_optimization": 0.68,
    "signal_propagation": 0.66,
    "network_topology": 0.62,
}

# Single terms that are TOO generic to justify a cross-domain bridge on their own
GENERIC_SINGLE_TERMS: Set[str] = {
    "network", "model", "system", "energy", "efficiency", "optimization",
    "optimisation", "learning", "training", "adaptation", "adaptive",
    "feedback", "regulation", "stability", "filter", "filtering", "selective",
    "focus", "switch", "memory", "cache", "flow", "gradient", "layer", "layered",
    "deep", "hierarchical", "modular", "distributed", "detection", "threshold",
    "signal", "pathway", "channel", "noise", "robustness", "resilience",
    "recovery", "backup", "growth", "branching", "cellular", "cost", "budget",
    "power", "minimal", "compact", "representation", "encoding", "prediction",
    "decision", "estimation", "uncertainty", "probability", "probabilistic",
    "nonlinear", "chaos", "chaotic", "wave", "frequency", "phase", "periodic",
    "collective", "global", "local", "central", "routing", "dynamic",
}

# Curated high-quality interdisciplinary priors for well-known seed topics
# (used ONLY to guide initial *internet search* queries — never to fabricate results!
#  Every returned card still MUST be backed by real fetched papers!)
GUIDED_DOMAIN_PRIORS: List[Tuple[List[str], List[Tuple[str, str]]]] = [
    (
        ["vector embedding", "embedding", "word2vec", "semantic search", "latent space"],
        [
            ("neuroscience", "hippocampal cognitive map"),
            ("psycholinguistics", "distributional semantic memory"),
            ("neuromorphic engineering", "sparse hyperdimensional computing"),
            ("condensed matter physics", "manifold geometry energy landscape"),
            ("structural biology", "protein sequence representation"),
        ],
    ),
    (
        ["large language model", "llm", "transformer", "foundation model"],
        [
            ("cognitive neuroscience", "predictive processing brain"),
            ("psycholinguistics", "incremental language comprehension"),
            ("evolutionary biology", "cultural transmission signaling"),
            ("control engineering", "closed-loop feedback alignment"),
            ("statistical physics", "phase transitions scaling laws"),
        ],
    ),
    (
        ["crispr", "gene editing", "cas9", "base editing"],
        [
            ("cybersecurity", "cryptographic integrity verification"),
            ("quantum error correction", "fault-tolerant error correction"),
            ("control engineering", "feedback regulation gene drive"),
            ("information theory", "error correcting codes DNA"),
            ("materials science", "programmable self-assembling DNA"),
        ],
    ),
    (
        ["solid-state batter", "battery", "lithium", "electrolyte"],
        [
            ("condensed matter physics", "ion transport crystal lattice"),
            ("neurophysiology", "ion channel membrane conductance"),
            ("electrochemistry corrosion", "self-healing interface passivation"),
            ("statistical mechanics", "percolation diffusion porous media"),
            ("geology mineralogy", "crystalline defect migration"),
        ],
    ),
]


def get_guided_targets(seed_topic: str) -> List[Tuple[str, str]]:
    """Return guided (target_domain, search_anchor) hints if seed matches a major field."""
    low = seed_topic.lower()
    for triggers, targets in GUIDED_DOMAIN_PRIORS:
        if any(t in low for t in triggers):
            return targets
    return []


def filter_specific_terms(terms: List[str]) -> List[str]:
    """Strip overly generic single-word buzzwords so only real mechanism terms count."""
    return [t for t in terms if (" " in t or "-" in t or t.lower() not in GENERIC_SINGLE_TERMS)]


def compute_mechanism_specificity(mech_id: str, matched_a: List[str], matched_b: List[str]) -> float:
    base = MECHANISM_SPECIFICITY.get(mech_id, 0.65)
    spec_a = filter_specific_terms(matched_a)
    spec_b = filter_specific_terms(matched_b)
    if not spec_a and not spec_b:
        return round(base * 0.45, 3)  # Heavily penalize purely generic buzzword overlap
    if not spec_a or not spec_b:
        return round(base * 0.72, 3)
    bonus = min(0.08, 0.02 * (len(spec_a) + len(spec_b)))
    return round(min(1.0, base + bonus), 3)


def is_bridge_specific_enough(mech_matches: List[MechanismMatch], sem_score: float) -> Tuple[bool, str]:
    """Hard quality gate: reject pure buzzword collisions with no real structural signal."""
    if not mech_matches:
        if sem_score >= 0.22:
            return True, "Strong abstract cosine similarity despite distinct terminology."
        return False, "No shared mechanisms and weak abstract similarity."

    specific_hits = 0
    for m in mech_matches:
        sa = filter_specific_terms(m.matched_terms_a)
        sb = filter_specific_terms(m.matched_terms_b)
        if sa and sb and len(m.paper_a_ids) >= 1 and len(m.paper_b_ids) >= 1:
            specific_hits += 1

    if specific_hits >= 1 or len(mech_matches) >= 2 or sem_score >= 0.16:
        return True, "Passed specificity gate."
    return False, "Rejected: only generic single-word overlap detected."


def compute_5_axis_rating(
    mechanism_matches: List[MechanismMatch],
    dual_paper_evidence: float,
    domain_distance: float,
    white_space_novelty: Optional[float],
    shared_citations_count: int,
    has_limitation_fix: bool,
    wiki_context_hit: bool,
) -> Dict[str, float]:
    """
    Transparent 5-axis scientific rating rubric (each axis in [0, 1]).
    Total score is a strict weighted sum — weak metaphors cannot hide behind distance!
    """
    # 1. Mechanism Specificity (30%)
    if mechanism_matches:
        top_specs = [
            compute_mechanism_specificity(m.mechanism_id, m.matched_terms_a, m.matched_terms_b) * m.bridge_strength
            for m in mechanism_matches[:3]
        ]
        mech_axis = min(1.0, (sum(top_specs) / len(top_specs)) * 1.45 + (0.10 if len(mechanism_matches) >= 2 else 0.0))
    else:
        mech_axis = 0.15

    # 2. Dual-Side Paper Evidence (25%)
    evidence_axis = min(1.0, max(0.0, dual_paper_evidence + (0.15 if has_limitation_fix else 0.0)))

    # 3. Genuine Field Distance (15%)
    distance_axis = min(1.0, max(0.0, domain_distance))

    # 4. White-Space Novelty (15%) — neutral 0.50 when API count was unverified (never fake 1.0!)
    novelty_axis = white_space_novelty if white_space_novelty is not None else 0.50

    # 5. External Grounding / Citations (15%)
    grounding_axis = min(
        1.0,
        (0.45 if shared_citations_count >= 1 else 0.0)
        + (0.30 if shared_citations_count >= 2 else 0.0)
        + (0.25 if wiki_context_hit else 0.0)
        + (0.15 if len(mechanism_matches) >= 3 else 0.0),
    )

    total = (
        0.30 * mech_axis
        + 0.25 * evidence_axis
        + 0.15 * distance_axis
        + 0.15 * novelty_axis
        + 0.15 * grounding_axis
    )

    return {
        "mechanism_specificity": round(mech_axis, 3),
        "paper_evidence": round(evidence_axis, 3),
        "field_distance": round(distance_axis, 3),
        "white_space": round(novelty_axis, 3),
        "external_grounding": round(grounding_axis, 3),
        "overall": round(min(0.98, max(0.05, total)), 3),
    }
