"""
Expanded Cross-Disciplinary Domain Atlas (52 fields) + 5 Thinking Lenses.

Supports discovering far more than 5 interdisciplinary bridges by reasoning
from 5 distinct scientific perspectives:
  - mechanism   : shared operational/structural mechanism
  - math_iso    : shared mathematical/algorithmic formalism
  - biomimicry  : biological or natural systems solving an analogous problem
  - open_web    : Wikipedia links + open-world Swanson ABC pivots across the web
  - problem_fix : another industry facing the same failure mode or bottleneck
"""

from typing import Dict, List, Set, Tuple


THINKING_LENSES: Dict[str, Dict] = {
    "mechanism": {
        "label": "Mechanism Analogy",
        "description": "Shared operational mechanism under different jargon.",
    },
    "math_iso": {
        "label": "Math / Algo Isomorphism",
        "description": "Same underlying equations, optimization objectives, or graph structure.",
        "anchors": [
            "differential equation", "variational principle", "spectral graph",
            "bayesian filtering", "optimal transport", "stochastic process",
            "inverse problem", "markov decision", "information bound", "laplacian",
        ],
    },
    "biomimicry": {
        "label": "Nature & Biomimicry",
        "description": "Biological or ecological systems that evolved a working solution.",
        "anchors": [
            "morphogenesis", "evolutionary adaptation", "swarm intelligence",
            "immune recognition", "synaptic plasticity", "vascular transport",
            "homeostasis", "self-healing", "biomimetic", "cellular signaling",
        ],
    },
    "open_web": {
        "label": "Open-Web Pivot",
        "description": "Unexpected fields discovered via live Wikipedia links & Swanson ABC.",
    },
    "problem_fix": {
        "label": "Bottleneck Transfer",
        "description": "Distant engineering/research field already solving a similar failure mode.",
        "anchors": [
            "drift mitigation", "fault tolerance", "noise suppression",
            "scaling limit", "thermal dissipation", "latency reduction",
            "interpretability", "catastrophic failure", "calibration", "resilience",
        ],
    },
}


# 52 diverse domains covering science, medicine, engineering, earth, economics, and humanities
EXPANDED_ATLAS: List[Dict] = [
    # Life Sciences
    {"domain": "neuroscience", "group": "life_sciences", "lens": "biomimicry", "mechanisms": ["adaptive_plasticity", "signal_propagation", "sparse_representation", "attention_gating", "oscillation_sync", "memory_retrieval", "bayesian_inference", "network_topology"]},
    {"domain": "evolutionary biology", "group": "life_sciences", "lens": "biomimicry", "mechanisms": ["stochastic_optimization", "self_assembly", "error_redundancy", "game_incentives", "hierarchical_multiscale", "adaptive_plasticity"]},
    {"domain": "mycology and fungal networks", "group": "life_sciences", "lens": "biomimicry", "mechanisms": ["network_topology", "diffusion_transport", "decentralized_swarm", "error_redundancy", "energy_thermodynamics", "self_assembly"]},
    {"domain": "structural biology", "group": "life_sciences", "lens": "biomimicry", "mechanisms": ["self_assembly", "energy_thermodynamics", "stochastic_optimization", "hierarchical_multiscale", "error_redundancy"]},
    {"domain": "synthetic biology", "group": "life_sciences", "lens": "biomimicry", "mechanisms": ["feedback_homeostasis", "signal_propagation", "oscillation_sync", "error_redundancy", "self_assembly"]},
    {"domain": "plant physiology", "group": "life_sciences", "lens": "biomimicry", "mechanisms": ["diffusion_transport", "feedback_homeostasis", "energy_thermodynamics", "self_assembly", "signal_propagation"]},
    {"domain": "microbiome ecology", "group": "life_sciences", "lens": "biomimicry", "mechanisms": ["game_incentives", "feedback_homeostasis", "network_topology", "phase_criticality", "immune_anomaly"]},
    # Medicine & Health
    {"domain": "immunology", "group": "medicine", "lens": "biomimicry", "mechanisms": ["immune_anomaly", "adaptive_plasticity", "memory_retrieval", "decentralized_swarm", "feedback_homeostasis"]},
    {"domain": "cardiology electrophysiology", "group": "medicine", "lens": "mechanism", "mechanisms": ["oscillation_sync", "signal_propagation", "phase_criticality", "feedback_homeostasis", "network_topology"]},
    {"domain": "epidemiology", "group": "public_health", "lens": "math_iso", "mechanisms": ["network_topology", "diffusion_transport", "phase_criticality", "causal_intervention", "bayesian_inference", "game_incentives"]},
    {"domain": "sleep neurobiology", "group": "medicine", "lens": "biomimicry", "mechanisms": ["memory_retrieval", "oscillation_sync", "sparse_representation", "adaptive_plasticity", "error_redundancy"]},
    {"domain": "biomechanics and prosthetics", "group": "medicine", "lens": "problem_fix", "mechanisms": ["feedback_homeostasis", "signal_propagation", "energy_thermodynamics", "adaptive_plasticity", "error_redundancy"]},
    {"domain": "ophthalmology and vision science", "group": "medicine", "lens": "biomimicry", "mechanisms": ["sparse_representation", "attention_gating", "signal_propagation", "hierarchical_multiscale", "bayesian_inference"]},
    # Computer Science & Math
    {"domain": "machine learning", "group": "computer_science", "lens": "math_iso", "mechanisms": ["adaptive_plasticity", "sparse_representation", "attention_gating", "stochastic_optimization", "hierarchical_multiscale", "bayesian_inference", "memory_retrieval", "diffusion_transport"]},
    {"domain": "cybersecurity", "group": "computer_science", "lens": "problem_fix", "mechanisms": ["immune_anomaly", "game_incentives", "error_redundancy", "network_topology", "causal_intervention", "attention_gating"]},
    {"domain": "cryptography and consensus", "group": "computer_science", "lens": "math_iso", "mechanisms": ["decentralized_swarm", "game_incentives", "error_redundancy", "network_topology", "sparse_representation"]},
    {"domain": "information theory", "group": "mathematics", "lens": "math_iso", "mechanisms": ["sparse_representation", "error_redundancy", "bayesian_inference", "energy_thermodynamics", "signal_propagation"]},
    {"domain": "operations research", "group": "mathematics", "lens": "math_iso", "mechanisms": ["stochastic_optimization", "network_topology", "game_incentives", "diffusion_transport", "hierarchical_multiscale"]},
    {"domain": "differential geometry", "group": "mathematics", "lens": "math_iso", "mechanisms": ["sparse_representation", "diffusion_transport", "hierarchical_multiscale", "phase_criticality", "network_topology"]},
    {"domain": "causal inference statistics", "group": "mathematics", "lens": "math_iso", "mechanisms": ["causal_intervention", "bayesian_inference", "network_topology", "error_redundancy"]},
    # Physics & Space
    {"domain": "statistical physics", "group": "physics", "lens": "math_iso", "mechanisms": ["phase_criticality", "energy_thermodynamics", "diffusion_transport", "stochastic_optimization", "hierarchical_multiscale", "oscillation_sync"]},
    {"domain": "quantum error correction", "group": "physics", "lens": "problem_fix", "mechanisms": ["error_redundancy", "network_topology", "phase_criticality", "sparse_representation", "feedback_homeostasis"]},
    {"domain": "astrophysics and cosmology", "group": "astronomy", "lens": "math_iso", "mechanisms": ["phase_criticality", "diffusion_transport", "oscillation_sync", "hierarchical_multiscale", "causal_intervention", "sparse_representation"]},
    {"domain": "fluid dynamics", "group": "physics", "lens": "math_iso", "mechanisms": ["diffusion_transport", "phase_criticality", "oscillation_sync", "energy_thermodynamics", "hierarchical_multiscale"]},
    {"domain": "optics and photonics", "group": "physics", "lens": "mechanism", "mechanisms": ["oscillation_sync", "signal_propagation", "sparse_representation", "energy_thermodynamics", "attention_gating"]},
    {"domain": "plasma physics", "group": "physics", "lens": "problem_fix", "mechanisms": ["feedback_homeostasis", "phase_criticality", "oscillation_sync", "diffusion_transport", "energy_thermodynamics"]},
    # Materials & Chemistry
    {"domain": "condensed matter materials", "group": "materials", "lens": "mechanism", "mechanisms": ["self_assembly", "phase_criticality", "energy_thermodynamics", "oscillation_sync", "error_redundancy"]},
    {"domain": "acoustics and metamaterials", "group": "materials", "lens": "mechanism", "mechanisms": ["oscillation_sync", "signal_propagation", "self_assembly", "sparse_representation", "energy_thermodynamics"]},
    {"domain": "microfluidics", "group": "materials", "lens": "mechanism", "mechanisms": ["diffusion_transport", "signal_propagation", "self_assembly", "feedback_homeostasis", "energy_thermodynamics"]},
    {"domain": "catalysis and surface chemistry", "group": "chemistry", "lens": "mechanism", "mechanisms": ["energy_thermodynamics", "stochastic_optimization", "diffusion_transport", "self_assembly", "feedback_homeostasis"]},
    {"domain": "polymer science", "group": "materials", "lens": "problem_fix", "mechanisms": ["self_assembly", "error_redundancy", "phase_criticality", "hierarchical_multiscale", "energy_thermodynamics"]},
    {"domain": "additive manufacturing", "group": "materials", "lens": "problem_fix", "mechanisms": ["self_assembly", "hierarchical_multiscale", "feedback_homeostasis", "stochastic_optimization", "error_redundancy"]},
    # Engineering & Energy
    {"domain": "neuromorphic engineering", "group": "engineering", "lens": "biomimicry", "mechanisms": ["signal_propagation", "adaptive_plasticity", "energy_thermodynamics", "sparse_representation", "oscillation_sync"]},
    {"domain": "control engineering", "group": "engineering", "lens": "problem_fix", "mechanisms": ["feedback_homeostasis", "bayesian_inference", "error_redundancy", "oscillation_sync", "causal_intervention"]},
    {"domain": "robotics locomotion", "group": "engineering", "lens": "biomimicry", "mechanisms": ["feedback_homeostasis", "oscillation_sync", "adaptive_plasticity", "decentralized_swarm", "energy_thermodynamics"]},
    {"domain": "telecommunications networks", "group": "engineering", "lens": "problem_fix", "mechanisms": ["signal_propagation", "error_redundancy", "attention_gating", "network_topology", "game_incentives"]},
    {"domain": "structural architecture", "group": "civil_engineering", "lens": "problem_fix", "mechanisms": ["error_redundancy", "hierarchical_multiscale", "energy_thermodynamics", "self_assembly", "oscillation_sync"]},
    {"domain": "urban transportation routing", "group": "civil_engineering", "lens": "problem_fix", "mechanisms": ["network_topology", "signal_propagation", "diffusion_transport", "decentralized_swarm", "feedback_homeostasis"]},
    {"domain": "power grid stability", "group": "energy", "lens": "problem_fix", "mechanisms": ["oscillation_sync", "feedback_homeostasis", "network_topology", "phase_criticality", "error_redundancy"]},
    {"domain": "water treatment membranes", "group": "chemical_engineering", "lens": "problem_fix", "mechanisms": ["diffusion_transport", "attention_gating", "error_redundancy", "energy_thermodynamics", "self_assembly"]},
    {"domain": "semiconductor chip design", "group": "engineering", "lens": "problem_fix", "mechanisms": ["hierarchical_multiscale", "energy_thermodynamics", "signal_propagation", "stochastic_optimization", "error_redundancy"]},
    # Ecology & Earth
    {"domain": "ant colony foraging", "group": "ecology", "lens": "biomimicry", "mechanisms": ["decentralized_swarm", "stochastic_optimization", "network_topology", "diffusion_transport", "adaptive_plasticity"]},
    {"domain": "ecological coral reefs", "group": "ecology", "lens": "mechanism", "mechanisms": ["phase_criticality", "feedback_homeostasis", "network_topology", "error_redundancy", "self_assembly"]},
    {"domain": "climate dynamics", "group": "earth_science", "lens": "math_iso", "mechanisms": ["phase_criticality", "diffusion_transport", "feedback_homeostasis", "hierarchical_multiscale", "oscillation_sync"]},
    {"domain": "seismology and geophysics", "group": "earth_science", "lens": "problem_fix", "mechanisms": ["oscillation_sync", "signal_propagation", "phase_criticality", "bayesian_inference", "sparse_representation"]},
    {"domain": "oceanography", "group": "earth_science", "lens": "mechanism", "mechanisms": ["diffusion_transport", "oscillation_sync", "phase_criticality", "hierarchical_multiscale", "feedback_homeostasis"]},
    {"domain": "precision agriculture", "group": "agriculture", "lens": "problem_fix", "mechanisms": ["feedback_homeostasis", "bayesian_inference", "decentralized_swarm", "energy_thermodynamics", "causal_intervention"]},
    # Economics, Cognitive & Humanities
    {"domain": "behavioral economics", "group": "social_science", "lens": "mechanism", "mechanisms": ["game_incentives", "bayesian_inference", "attention_gating", "adaptive_plasticity", "phase_criticality"]},
    {"domain": "finance systemic risk", "group": "economics", "lens": "problem_fix", "mechanisms": ["phase_criticality", "network_topology", "game_incentives", "diffusion_transport", "causal_intervention"]},
    {"domain": "supply chain resilience", "group": "operations", "lens": "problem_fix", "mechanisms": ["network_topology", "diffusion_transport", "feedback_homeostasis", "error_redundancy", "game_incentives"]},
    {"domain": "psycholinguistics", "group": "cognitive_science", "lens": "mechanism", "mechanisms": ["hierarchical_multiscale", "bayesian_inference", "attention_gating", "memory_retrieval", "sparse_representation"]},
    {"domain": "music theory and acoustics", "group": "humanities", "lens": "math_iso", "mechanisms": ["oscillation_sync", "hierarchical_multiscale", "sparse_representation", "memory_retrieval", "attention_gating"]},
    {"domain": "law and algorithmic governance", "group": "law", "lens": "problem_fix", "mechanisms": ["game_incentives", "causal_intervention", "error_redundancy", "feedback_homeostasis", "attention_gating"]},
    {"domain": "archaeology and paleontology", "group": "humanities", "lens": "math_iso", "mechanisms": ["bayesian_inference", "causal_intervention", "sparse_representation", "hierarchical_multiscale", "network_topology"]},
]


# Comprehensive group keywords so all 50+ topics never echo back their own field!
EXTRA_DOMAIN_GROUPS: Dict[str, str] = {
    "diffusion model": "computer_science",
    "reinforcement learning": "computer_science",
    "graph neural": "computer_science",
    "federated learning": "computer_science",
    "zero-knowledge": "computer_science",
    "homomorphic": "computer_science",
    "compiler": "computer_science",
    "misinformation": "social_science",
    "protein folding": "life_sciences",
    "optogenetic": "life_sciences",
    "synthetic bio": "life_sciences",
    "microbiome": "life_sciences",
    "tissue engineer": "medicine",
    "alzheimer": "medicine",
    "immunotherap": "medicine",
    "antimicrobial": "medicine",
    "vaccine": "medicine",
    "bioprint": "medicine",
    "sleep memory": "medicine",
    "nuclear fusion": "physics",
    "fusion plasma": "physics",
    "dark matter": "astronomy",
    "gravitational wave": "astronomy",
    "photonic": "physics",
    "thermoelectric": "materials",
    "perovskite": "energy",
    "solar cell": "energy",
    "electrolysis": "energy",
    "hydrogen": "energy",
    "metamaterial": "materials",
    "self-healing concrete": "civil_engineering",
    "carbon capture": "chemical_engineering",
    "desalination": "chemical_engineering",
    "earthquake": "earth_science",
    "glacier": "earth_science",
    "wildfire": "earth_science",
    "coral reef": "ecology",
    "soft robot": "engineering",
    "drone swarm": "engineering",
    "aerodynamic": "engineering",
    "turbulence": "physics",
    "traffic": "civil_engineering",
    "contagion": "economics",
    "music harmony": "humanities",
    "judicial": "law",
    "agriculture": "agriculture",
    "epidemic": "public_health",
}
