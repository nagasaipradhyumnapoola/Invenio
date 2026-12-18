"""
Domain-agnostic structural mechanism ontology and cross-disciplinary domain atlas.

Maps field-specific jargon from distant disciplines (e.g., 'synaptic plasticity'
in neurology and 'backpropagation' in machine learning) onto shared abstract
mechanisms so Invenio can discover high-distance, high-analogy research bridges.
"""

import re
from typing import Dict, List, Optional, Tuple


# Each mechanism describes a universal pattern that appears across completely
# different scientific fields under different terminology.
MECHANISMS: Dict[str, Dict] = {
    "adaptive_plasticity": {
        "label": "Adaptive Plasticity & Learning",
        "description": "Systems that adjust internal weights, strengths, or rules from experience and error signals.",
        "terms": [
            "plasticity", "synaptic", "hebbian", "long-term potentiation", "ltp",
            "backpropagation", "gradient descent", "weight update", "reinforcement",
            "adaptation", "adaptive", "learning rule", "fine-tuning", "meta-learning",
            "neuroplasticity", "conditioning", "habit", "memory consolidation",
            "parameter update", "online learning", "self-tuning", "training",
        ],
    },
    "signal_propagation": {
        "label": "Signal Propagation & Routing",
        "description": "How discrete or continuous signals travel, attenuate, amplify, and route across connected nodes.",
        "terms": [
            "propagation", "firing", "spike", "spiking", "axon", "action potential",
            "neural network", "message passing", "feedforward", "routing", "transmission",
            "relay", "bandwidth", "latency", "conduction", "wavefront", "signaling",
            "signalling", "cascade", "pathway", "channel", "throughput", "packet",
            "telegraph", "impulse", "broadcast", "diffusion signal",
        ],
    },
    "sparse_representation": {
        "label": "Sparse Coding & Compression",
        "description": "Encoding rich information efficiently using only a small subset of active units or features.",
        "terms": [
            "sparse", "sparsity", "compression", "autoencoder", "bottleneck",
            "dimensionality reduction", "latent", "manifold", "embedding", "encoding",
            "efficient coding", "predictive coding", "information bottleneck",
            "pruning", "compressed sensing", "feature extraction", "representation",
            "quantization", "low-rank", "parsimonious", "minimal", "compact",
        ],
    },
    "feedback_homeostasis": {
        "label": "Feedback Control & Homeostasis",
        "description": "Closed-loop regulation maintaining stability or tracking targets under external disturbance.",
        "terms": [
            "feedback", "homeostasis", "homeostatic", "negative feedback", "closed-loop",
            "pid", "control theory", "controller", "regulation", "stability", "stabilize",
            "equilibrium", "setpoint", "dampening", "damping", "self-regulating",
            "autoregulation", "cybernetics", "error correction", "thermoregulation",
            "compensation", "servo", "governor", "oscillation damping",
        ],
    },
    "attention_gating": {
        "label": "Selective Attention & Gating",
        "description": "Dynamically allocating finite capacity toward salient inputs while suppressing noise.",
        "terms": [
            "attention", "gating", "salience", "selective", "filter", "filtering",
            "focus", "priority", "inhibition", "inhibitory", "lateral inhibition",
            "transformer", "self-attention", "arousal", "gain control", "thresholding",
            "masking", "switch", "modulation", "neuromodulation", "bottleneck",
            "spotlight", "resource allocation", "prioritization",
        ],
    },
    "network_topology": {
        "label": "Graph Topology & Connectivity",
        "description": "Structure of hubs, clusters, small-world paths, and modular communities governing function.",
        "terms": [
            "graph", "topology", "network", "small-world", "scale-free", "hub",
            "connectome", "connectivity", "centrality", "modularity", "cluster",
            "community", "shortest path", "percolation", "resilience", "robustness",
            "node", "edge", "adjacency", "spectral", "motifs", "wiring", "circuit",
        ],
    },
    "decentralized_swarm": {
        "label": "Decentralized Swarm Coordination",
        "description": "Global intelligence or order emerging from simple local rules without central control.",
        "terms": [
            "swarm", "emergent", "emergence", "self-organizing", "self-organization",
            "collective", "flocking", "foraging", "pheromone", "stigmergy", "colony",
            "multi-agent", "distributed", "decentralized", "consensus", "local rules",
            "boids", "ant colony", "particle swarm", "quorum sensing", "cellular automata",
            "synchronization", "coordina",
        ],
    },
    "stochastic_optimization": {
        "label": "Stochastic Search & Optimization",
        "description": "Finding high-performing configurations in noisy, vast, non-convex landscapes.",
        "terms": [
            "optimization", "optimisation", "stochastic", "annealing", "simulated annealing",
            "evolutionary", "genetic algorithm", "mutation", "selection", "fitness",
            "exploration", "exploitation", "bandit", "monte carlo", "heuristic",
            "metaheuristic", "search space", "landscape", "local minima", "convergence",
            "objective function", "pareto", "variational", "energy minimization",
        ],
    },
    "oscillation_sync": {
        "label": "Oscillation, Resonance & Phase Sync",
        "description": "Rhythmic cycles and phase coupling coordinating distant elements in time.",
        "terms": [
            "oscillation", "oscillatory", "rhythm", "rhythmic", "resonance", "resonant",
            "frequency", "phase", "synchrony", "synchronization", "entrainment",
            "harmonic", "periodic", "circadian", "theta", "gamma", "alpha wave",
            "fourier", "spectral", "wave", "coupled oscillator", "kuramoto", "acoustic",
        ],
    },
    "immune_anomaly": {
        "label": "Self/Non-Self Anomaly Detection",
        "description": "Distinguishing benign patterns from novel threats and mounting targeted responses.",
        "terms": [
            "immune", "immunity", "antibody", "antigen", "pathogen", "anomaly detection",
            "intrusion detection", "outlier detection", "self/non-self", "self-nonself",
            "adversarial attack", "immune memory", "vaccination", "t-cell", "b-cell",
            "innate immune", "adaptive immune", "quarantine", "fraud detection",
            "cybersecurity", "autoimmune", "threat response", "immunology",
        ],
    },
    "diffusion_transport": {
        "label": "Diffusion & Optimal Transport",
        "description": "Stochastic or directed flow of particles, heat, nutrients, mass, or probability density.",
        "terms": [
            "diffusion", "transport", "flow", "gradient", "flux", "brownian",
            "fokker-planck", "advection", "permeability", "osmosis", "capillary",
            "vascular", "nutrient", "supply chain", "logistics", "fluid", "turbulence",
            "dispersion", "mixing", "generative diffusion", "denoising", "langevin",
            "mass transfer", "heat transfer", "conductance",
        ],
    },
    "phase_criticality": {
        "label": "Phase Transitions & Criticality",
        "description": "Abrupt qualitative regime shifts triggered by small parameter changes near a threshold.",
        "terms": [
            "phase transition", "criticality", "critical point", "tipping point",
            "bifurcation", "threshold", "avalanches", "power law", "regime shift",
            "hysteresis", "metastable", "percolation", "catastrophe", "instability",
            "emergence", "symmetry breaking", "order parameter", "chaos", "chaotic",
            "nonlinear", "edge of chaos", "scaling law",
        ],
    },
    "bayesian_inference": {
        "label": "Probabilistic & Predictive Inference",
        "description": "Updating internal beliefs from noisy observations under uncertainty.",
        "terms": [
            "bayesian", "posterior", "prior", "inference", "uncertainty", "probabilistic",
            "predictive", "prediction error", "free energy", "kalman", "likelihood",
            "belief", "estimation", "latent variable", "markov", "hidden markov",
            "active inference", "entropy", "surprise", "evidence accumulation",
            "decision making", "signal detection", "calibration",
        ],
    },
    "error_redundancy": {
        "label": "Redundancy, Error Correction & Repair",
        "description": "Preserving function despite noise, damage, mutation, or component failure.",
        "terms": [
            "error correction", "fault tolerance", "redundancy", "redundant", "repair",
            "self-repair", "regeneration", "healing", "resilience", "robustness",
            "recovery", "degradation", "noise tolerant", "noise robust", "parity",
            "checksum", "dna repair", "neurogenesis", "graceful degradation",
            "reliability", "backup", "compensatory", "plastic recovery",
        ],
    },
    "memory_retrieval": {
        "label": "Associative Memory & Retrieval",
        "description": "Storing, indexing, and recalling structured episodes or patterns from partial cues.",
        "terms": [
            "memory", "retrieval", "recall", "associative", "hopfield", "hippocampus",
            "episodic", "working memory", "long-term memory", "replay", "cache",
            "indexing", "content-addressable", "key-value", "lookup", "attractor",
            "engram", "consolidation", "forgetting", "retention", "context window",
        ],
    },
    "hierarchical_multiscale": {
        "label": "Hierarchical Multi-Scale Composition",
        "description": "Decomposing complex wholes into nested abstractions across spatial or temporal scales.",
        "terms": [
            "hierarchical", "hierarchy", "multi-scale", "multiscale", "coarse-graining",
            "abstraction", "composition", "compositional", "modular", "layered",
            "pyramidal", "fractal", "nested", "renormalization", "microscopic",
            "macroscopic", "deep", "cortical", "taxonomy", "decomposition",
        ],
    },
    "game_incentives": {
        "label": "Game Theory & Strategic Incentives",
        "description": "Outcomes shaped by competing or cooperating agents maximizing individual utility.",
        "terms": [
            "game theory", "game-theoretic", "nash equilibrium", "incentive", "mechanism design",
            "auction", "evolutionary game", "prisoner's dilemma", "free-rider", "bargaining",
            "adversarial game", "minimax", "zero-sum", "coalition", "reputation system",
            "market mechanism", "payoff matrix", "strategic equilibrium", "multi-player",
        ],
    },
    "energy_thermodynamics": {
        "label": "Energy Efficiency & Thermodynamics",
        "description": "Operating under strict energetic, metabolic, or entropic cost constraints.",
        "terms": [
            "energy", "metabolic", "thermodynamic", "entropy", "dissipation",
            "efficiency", "low-power", "atp", "cost constraint", "thermal", "heat",
            "landauer", "reversible", "energy landscape", "hamiltonian", "free energy",
            "resource-constrained", "budget", "neuromorphic", "green", "power consumption",
        ],
    },
    "self_assembly": {
        "label": "Self-Assembly & Morphogenesis",
        "description": "Forming intricate macroscopic patterns and materials from local physical interactions.",
        "terms": [
            "self-assembly", "morphogenesis", "turing pattern", "reaction-diffusion",
            "folding", "protein folding", "origami", "crystal", "growth", "branching",
            "cellular", "pattern formation", "biomimetic", "scaffold", "microstructure",
            "fabrication", "additive", "programmable matter", "metamaterial",
        ],
    },
    "causal_intervention": {
        "label": "Causal Mechanisms & Intervention",
        "description": "Disentangling true cause-effect structure from mere correlation via perturbations.",
        "terms": [
            "causal", "causality", "intervention", "counterfactual", "perturbation",
            "ablation", "knockout", "confounder", "structural equation", "mediation",
            "root cause", "attribution", "dag", "treatment effect", "randomized",
            "stimulus", "lesion", "sensitivity analysis", "mechanistic",
        ],
    },
}


# Curated cross-disciplinary domain atlas for Auto-Discovery Mode.
# Each entry lists its high-level discipline group (used to enforce genuine
# domain distance!) and natural mechanism affinities.
DOMAIN_ATLAS: List[Dict] = [
    {"domain": "neuroscience", "group": "life_sciences", "mechanisms": ["adaptive_plasticity", "signal_propagation", "sparse_representation", "attention_gating", "oscillation_sync", "memory_retrieval", "bayesian_inference", "energy_thermodynamics", "network_topology"]},
    {"domain": "machine learning", "group": "computer_science", "mechanisms": ["adaptive_plasticity", "sparse_representation", "attention_gating", "stochastic_optimization", "hierarchical_multiscale", "bayesian_inference", "memory_retrieval", "diffusion_transport"]},
    {"domain": "neuromorphic engineering", "group": "engineering", "mechanisms": ["signal_propagation", "adaptive_plasticity", "energy_thermodynamics", "sparse_representation", "oscillation_sync"]},
    {"domain": "immunology", "group": "medicine", "mechanisms": ["immune_anomaly", "adaptive_plasticity", "memory_retrieval", "decentralized_swarm", "feedback_homeostasis", "signal_propagation"]},
    {"domain": "cybersecurity", "group": "computer_science", "mechanisms": ["immune_anomaly", "game_incentives", "error_redundancy", "network_topology", "causal_intervention", "attention_gating"]},
    {"domain": "mycology and fungal networks", "group": "life_sciences", "mechanisms": ["network_topology", "diffusion_transport", "decentralized_swarm", "error_redundancy", "energy_thermodynamics", "self_assembly"]},
    {"domain": "urban transportation routing", "group": "civil_engineering", "mechanisms": ["network_topology", "signal_propagation", "diffusion_transport", "decentralized_swarm", "feedback_homeostasis", "stochastic_optimization"]},
    {"domain": "ant colony foraging", "group": "ecology", "mechanisms": ["decentralized_swarm", "stochastic_optimization", "network_topology", "diffusion_transport", "adaptive_plasticity"]},
    {"domain": "statistical physics", "group": "physics", "mechanisms": ["phase_criticality", "energy_thermodynamics", "diffusion_transport", "stochastic_optimization", "hierarchical_multiscale", "oscillation_sync"]},
    {"domain": "condensed matter materials", "group": "materials", "mechanisms": ["self_assembly", "phase_criticality", "energy_thermodynamics", "oscillation_sync", "error_redundancy"]},
    {"domain": "quantum error correction", "group": "physics", "mechanisms": ["error_redundancy", "network_topology", "phase_criticality", "sparse_representation", "feedback_homeostasis"]},
    {"domain": "control engineering", "group": "engineering", "mechanisms": ["feedback_homeostasis", "bayesian_inference", "error_redundancy", "oscillation_sync", "causal_intervention"]},
    {"domain": "cardiology electrophysiology", "group": "medicine", "mechanisms": ["oscillation_sync", "signal_propagation", "phase_criticality", "feedback_homeostasis", "network_topology"]},
    {"domain": "epidemiology", "group": "public_health", "mechanisms": ["network_topology", "diffusion_transport", "phase_criticality", "causal_intervention", "bayesian_inference", "game_incentives"]},
    {"domain": "behavioral economics", "group": "social_science", "mechanisms": ["game_incentives", "bayesian_inference", "attention_gating", "adaptive_plasticity", "phase_criticality"]},
    {"domain": "supply chain resilience", "group": "operations", "mechanisms": ["network_topology", "diffusion_transport", "feedback_homeostasis", "error_redundancy", "game_incentives", "stochastic_optimization"]},
    {"domain": "evolutionary biology", "group": "life_sciences", "mechanisms": ["stochastic_optimization", "self_assembly", "error_redundancy", "game_incentives", "hierarchical_multiscale", "adaptive_plasticity"]},
    {"domain": "ecological coral reefs", "group": "ecology", "mechanisms": ["phase_criticality", "feedback_homeostasis", "network_topology", "error_redundancy", "self_assembly", "diffusion_transport"]},
    {"domain": "robotics locomotion", "group": "engineering", "mechanisms": ["feedback_homeostasis", "oscillation_sync", "adaptive_plasticity", "decentralized_swarm", "energy_thermodynamics"]},
    {"domain": "acoustics and metamaterials", "group": "materials", "mechanisms": ["oscillation_sync", "signal_propagation", "self_assembly", "sparse_representation", "energy_thermodynamics"]},
    {"domain": "structural biology protein folding", "group": "life_sciences", "mechanisms": ["self_assembly", "energy_thermodynamics", "stochastic_optimization", "hierarchical_multiscale", "error_redundancy"]},
    {"domain": "cryptography and distributed consensus", "group": "computer_science", "mechanisms": ["decentralized_swarm", "game_incentives", "error_redundancy", "network_topology", "sparse_representation"]},
    {"domain": "power grid stability", "group": "energy", "mechanisms": ["oscillation_sync", "feedback_homeostasis", "network_topology", "phase_criticality", "error_redundancy"]},
    {"domain": "psycholinguistics", "group": "cognitive_science", "mechanisms": ["hierarchical_multiscale", "bayesian_inference", "attention_gating", "memory_retrieval", "sparse_representation"]},
    {"domain": "microfluidics", "group": "materials", "mechanisms": ["diffusion_transport", "signal_propagation", "self_assembly", "feedback_homeostasis", "energy_thermodynamics"]},
    {"domain": "finance systemic risk", "group": "economics", "mechanisms": ["phase_criticality", "network_topology", "game_incentives", "diffusion_transport", "causal_intervention", "bayesian_inference"]},
    {"domain": "synthetic biology gene circuits", "group": "life_sciences", "mechanisms": ["feedback_homeostasis", "signal_propagation", "oscillation_sync", "error_redundancy", "self_assembly"]},
    {"domain": "climate dynamics", "group": "earth_science", "mechanisms": ["phase_criticality", "diffusion_transport", "feedback_homeostasis", "hierarchical_multiscale", "oscillation_sync"]},
]


# Aliases so common phrasings match their atlas group reliably
DOMAIN_GROUPS: Dict[str, str] = {
    "neuro": "life_sciences",
    "brain": "life_sciences",
    "neural": "life_sciences",
    "bio": "life_sciences",
    "fung": "life_sciences",
    "mycol": "life_sciences",
    "gene": "life_sciences",
    "protein": "life_sciences",
    "immun": "medicine",
    "cancer": "medicine",
    "cardio": "medicine",
    "clinic": "medicine",
    "medic": "medicine",
    "epidemi": "public_health",
    "pandemic": "public_health",
    "machine learning": "computer_science",
    "deep learning": "computer_science",
    "embedding": "computer_science",
    "vector": "computer_science",
    "transformer": "computer_science",
    "language model": "computer_science",
    "llm": "computer_science",
    "nlp": "computer_science",
    "ai": "computer_science",
    "artificial intelligence": "computer_science",
    "crispr": "life_sciences",
    "gene editing": "life_sciences",
    "genom": "life_sciences",
    "mrna": "life_sciences",
    "battery": "energy",
    "batteries": "energy",
    "lithium": "energy",
    "electrolyte": "energy",
    "solid-state": "energy",
    "superconduct": "materials",
    "cyber": "computer_science",
    "crypto": "computer_science",
    "algorithm": "computer_science",
    "computer": "computer_science",
    "software": "computer_science",
    "network routing": "civil_engineering",
    "traffic": "civil_engineering",
    "urban": "civil_engineering",
    "ant": "ecology",
    "swarm": "ecology",
    "coral": "ecology",
    "ecolog": "ecology",
    "forest": "ecology",
    "quantum": "physics",
    "thermo": "physics",
    "physics": "physics",
    "material": "materials",
    "acoustic": "materials",
    "fluid": "materials",
    "robot": "engineering",
    "control": "engineering",
    "power grid": "energy",
    "battery": "energy",
    "solar": "energy",
    "econom": "economics",
    "financ": "economics",
    "market": "economics",
    "supply chain": "operations",
    "logistic": "operations",
    "linguist": "cognitive_science",
    "language": "cognitive_science",
    "psych": "cognitive_science",
    "climate": "earth_science",
    "weather": "earth_science",
    "ocean": "earth_science",
}


def infer_domain_group(domain: str) -> str:
    from app.cross_domain.atlas_expanded import EXPANDED_ATLAS, EXTRA_DOMAIN_GROUPS

    d = domain.lower()
    # Check specific multi-word keywords first so e.g. "solid-state batteries" matches "energy"
    for prefix, group in EXTRA_DOMAIN_GROUPS.items():
        if prefix in d:
            return group
    for prefix, group in DOMAIN_GROUPS.items():
        if prefix in d:
            return group
    for entry in EXPANDED_ATLAS:
        if entry["domain"] == d or entry["domain"] in d or d in entry["domain"]:
            return entry["group"]
    for entry in DOMAIN_ATLAS:
        if entry["domain"] == d or entry["domain"] in d or d in entry["domain"]:
            return entry["group"]
    return "general"


def score_text_mechanisms(text: str) -> Tuple[Dict[str, float], Dict[str, List[str]]]:
    """
    Score a piece of text against all universal structural mechanisms.
    Returns (scores_by_mechanism_id, matched_terms_by_mechanism_id).
    """
    if not text:
        return {}, {}
    lower = text.lower()
    scores: Dict[str, float] = {}
    matched: Dict[str, List[str]] = {}
    for mech_id, meta in MECHANISMS.items():
        hits: List[str] = []
        for term in meta["terms"]:
            if term not in lower:
                continue
            # Use strict word boundaries for single words to avoid substring noise
            if " " not in term and "-" not in term:
                if re.search(rf"\b{re.escape(term)}\b", lower):
                    hits.append(term)
            else:
                hits.append(term)
        if hits:
            raw = len(set(hits))
            scores[mech_id] = round(min(1.0, raw / 4.0), 4)
            matched[mech_id] = sorted(set(hits))
    return scores, matched


def parse_domain_query(query: str, domain_b: Optional[str] = None) -> Tuple[str, Optional[str]]:
    """
    Parse user input into (domain_a, domain_b).
    Supports explicit domain_b as well as inline separators like:
      - 'neurology + machine learning'
      - 'mycology vs network routing'
      - 'immunology x cybersecurity'
      - 'neurology and machine learning'
    """
    cleaned = query.strip()
    if domain_b and domain_b.strip():
        return cleaned, domain_b.strip()

    # Explicit symbolic separators first
    for pattern in [
        r"\s*\+\s*",
        r"\s+vs\.?\s+",
        r"\s+versus\s+",
        r"\s+x\s+",
        r"\s*&\s*",
        r"\s*<->\s*",
        r"\s*↔\s*",
        r"\s+and\s+",
    ]:
        parts = re.split(pattern, cleaned, maxsplit=1, flags=re.IGNORECASE)
        if len(parts) == 2 and parts[0].strip() and parts[1].strip():
            # Only treat "and" as a domain separator when both sides are substantial
            if "and" in pattern and (len(parts[0].strip()) < 3 or len(parts[1].strip()) < 3):
                continue
            return parts[0].strip(), parts[1].strip()

    return cleaned, None
