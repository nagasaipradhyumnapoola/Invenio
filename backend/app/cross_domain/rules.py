"""
Strict Scientific Discovery Rules, Specificity Weights & 5-Axis Rating Rubric.

Ensures Invenio NEVER elevates shallow buzzword collisions (like two fields
both mentioning "network", "energy", or "model") as cross-domain breakthroughs.
Every candidate bridge must pass specificity checks and gets scored on 5
auditable axes.
"""

from typing import Dict, List, Set, Tuple

from app.cross_domain.mechanisms import MECHANISMS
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

# Guided search anchor phrase per mechanism (used to run high-precision queries!)
MECHANISM_SEARCH_ANCHORS: Dict[str, str] = {
    "adaptive_plasticity": "synaptic plasticity OR adaptive learning rule",
    "signal_propagation": "spike propagation OR signal routing",
    "sparse_representation": "sparse coding OR compressed sensing",
    "feedback_homeostasis": "homeostatic feedback control",
    "attention_gating": "selective attention gating",
    "network_topology": "small-world topology OR connectome",
    "decentralized_swarm": "stigmergy OR self-organization swarm",
    "stochastic_optimization": "evolutionary optimization landscape",
    "oscillation_sync": "coupled oscillator synchronization",
    "immune_anomaly": "adaptive immune anomaly detection",
    "diffusion_transport": "optimal transport diffusion",
    "phase_criticality": "phase transition criticality tipping point",
    "bayesian_inference": "active inference predictive coding",
    "error_redundancy": "error correction self-repair fault tolerance",
    "memory_retrieval": "associative memory Hopfield retrieval",
    "hierarchical_multiscale": "multiscale coarse-graining hierarchy",
    "game_incentives": "evolutionary game theory mechanism design",
    "energy_thermodynamics": "thermodynamic energy minimization",
    "self_assembly": "reaction-diffusion self-assembly morphogenesis",
    "causal_intervention": "causal intervention counterfactual",
}

# Unique, non-repetitive emergent field naming pool (no two cards share the same prefix!)
UNIQUE_EMERGENT_PATTERNS: Dict[str, List[str]] = {
    "adaptive_plasticity": ["Plastic {B} Learning", "Experience-Driven {B}", "Hebbian {B} Systems"],
    "signal_propagation": ["Pulsed {B} Signaling", "Event-Driven {B} Routing", "Spike-Flow {B}"],
    "sparse_representation": ["Sparse-Geometry {B}", "Compressed Latent {B}", "Parsimonious {B} Coding"],
    "feedback_homeostasis": ["Homeostatic {B} Control", "Self-Stabilizing {B}", "Closed-Loop {B}"],
    "attention_gating": ["Salience-Gated {B}", "Selective-Filter {B}", "Gain-Controlled {B}"],
    "network_topology": ["Connectomic {B}", "Small-World {B} Design", "Topological {B}"],
    "decentralized_swarm": ["Stigmergic {B}", "Swarm-Coordinated {B}", "Emergent {B} Agents"],
    "stochastic_optimization": ["Landscape-Guided {B}", "Noisy-Search {B}", "Evolutionary {B} Design"],
    "oscillation_sync": ["Phase-Locked {B}", "Resonant {B} Dynamics", "Rhythmic {B} Coupling"],
    "immune_anomaly": ["Self/Non-Self {B}", "Adaptive-Defense {B}", "Clonal-Selection {B}"],
    "diffusion_transport": ["Optimal-Transport {B}", "Flux-Guided {B}", "Diffusion-Field {B}"],
    "phase_criticality": ["Critical-State {B}", "Tipping-Point {B}", "Regime-Shift {B}"],
    "bayesian_inference": ["Predictive-Coding {B}", "Active-Inference {B}", "Belief-Updating {B}"],
    "error_redundancy": ["Self-Healing {B}", "Fault-Tolerant {B}", "Error-Correcting {B}"],
    "memory_retrieval": ["Associative-Recall {B}", "Attractor-Memory {B}", "Cue-Addressed {B}"],
    "hierarchical_multiscale": ["Multi-Scale {B}", "Coarse-Grained {B}", "Nested-Layer {B}"],
    "game_incentives": ["Incentive-Equilibrium {B}", "Strategic {B} Design", "Mechanism-Designed {B}"],
    "energy_thermodynamics": ["Low-Dissipation {B}", "Entropy-Aware {B}", "Thermodynamic {B}"],
    "self_assembly": ["Self-Assembling {B}", "Morphogenetic {B}", "Pattern-Forming {B}"],
    "causal_intervention": ["Interventional {B}", "Counterfactual {B}", "Causal-Map {B}"],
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


def pick_unique_emergent_name(
    seed_topic: str,
    target_domain: str,
    mech_matches: List[MechanismMatch],
    used_names: Set[str],
    used_templates: Set[str],
) -> str:
    """Guarantee every possibility card gets a distinct, natural, non-repetitive name."""
    t_clean = target_domain.replace(" and ", " & ").strip()
    # Keep a short clean noun for target domain
    t_words = [w for w in t_clean.split() if w.lower() not in {"of", "the", "for", "in", "&"}]
    short_b = " ".join(t_words[:2]).title()
    t_low = short_b.lower()

    for m in mech_matches:
        patterns = UNIQUE_EMERGENT_PATTERNS.get(m.mechanism_id, [])
        for pat in patterns:
            # Skip redundant repeats anywhere in pattern (e.g. "Immuno-Inspired Immunology", "Homeostatic Control Engineering Control")
            pat_words = [w.lower().strip("-s") for w in pat.replace("{B}", "").split() if len(w) > 3]
            if any(pw[:5] in t_low for pw in pat_words):
                continue
            candidate = pat.format(B=short_b)
            if candidate.lower() not in used_names and pat not in used_templates:
                used_names.add(candidate.lower())
                used_templates.add(pat)
                return candidate

    # Fallback: combine distinctive target term + seed noun
    s_words = [w for w in seed_topic.split() if len(w) > 3]
    s_head = s_words[-1].title() if s_words else seed_topic.title()
    candidate = f"{short_b} × {s_head}"
    suffix = 2
    base = candidate
    while candidate.lower() in used_names:
        candidate = f"{base} ({suffix})"
        suffix += 1
    used_names.add(candidate.lower())
    return candidate
