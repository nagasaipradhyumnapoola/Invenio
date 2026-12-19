"""Unit and API tests for Invenio's cross-domain multi-agent discovery engine."""

import sys
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.cross_domain.agents import AnalogyCorrelationAgent, EvidenceNoveltyAgent, HypothesisSynthesisAgent
from app.cross_domain.mechanisms import parse_domain_query, score_text_mechanisms
from app.main import app
from app.research.models import Author, Paper
from app.workspace.export import ExportService
from app.workspace.models import ReportSection, WorkspaceSession


def _make_paper(pid: str, title: str, abstract: str, keywords: list[str], source: str = "openalex", year: int = 2024, cites: int = 25) -> Paper:
    return Paper(
        id=pid,
        title=title,
        abstract=abstract,
        authors=[Author(name="Alice Researcher"), Author(name="Bob Scientist")],
        journal="Journal of Discovery",
        year=year,
        doi=f"10.1234/{pid.replace(':', '_')}",
        url=f"https://example.org/{pid}",
        citation_count=cites,
        keywords=keywords,
        source=source,
    )


def test_parse_domain_query_variants():
    assert parse_domain_query("neurology + machine learning") == ("neurology", "machine learning")
    assert parse_domain_query("mycology vs urban traffic routing") == ("mycology", "urban traffic routing")
    assert parse_domain_query("immunology x cybersecurity") == ("immunology", "cybersecurity")
    assert parse_domain_query("neurology and machine learning") == ("neurology", "machine learning")
    assert parse_domain_query("immunology", "cybersecurity") == ("immunology", "cybersecurity")
    assert parse_domain_query("immunology") == ("immunology", None)


def test_mechanism_matching_no_substring_noise():
    scores, matched = score_text_mechanisms("This clinical trial targets the European market using trustworthy methods.")
    assert "game_incentives" not in scores

    scores2, matched2 = score_text_mechanisms(
        "Hebbian synaptic plasticity modifies connection weights through adaptive learning rules and spike propagation."
    )
    assert "adaptive_plasticity" in scores2
    assert "signal_propagation" in scores2


def test_analogy_evidence_and_hypothesis_pipeline():
    papers_a = [
        _make_paper(
            "oa:a1",
            "Synaptic Plasticity in Cortical Networks",
            "Cortical circuits rely on Hebbian synaptic plasticity and sparse coding for adaptive learning. "
            "However, plasticity stability remains a challenge under continuous noisy input.",
            ["Neuroscience", "Synaptic plasticity", "Cortex"],
            source="openalex",
        ),
        _make_paper(
            "oa:a2",
            "Sparse Signal Propagation in Neural Tissue",
            "We demonstrate that spike propagation with lateral inhibition achieves efficient compression and low energy consumption.",
            ["Neurophysiology", "Action potential", "Inhibition"],
            source="openalex",
        ),
    ]
    papers_b = [
        _make_paper(
            "oa:b1",
            "Stabilizing Gradient Descent with Sparse Pruning",
            "We propose a novel weight update rule using backpropagation and sparse pruning that significantly improves "
            "adaptive learning stability under noisy input distributions.",
            ["Machine learning", "Pruning", "Gradient descent"],
            source="arxiv",
        ),
        _make_paper(
            "oa:b2",
            "Selective Attention Gating in Deep Transformers",
            "Using attention gating and bottleneck compression, our model routes signals efficiently and reduces energy cost.",
            ["Transformers", "Attention", "Compression"],
            source="crossref",
        ),
    ]

    corr = AnalogyCorrelationAgent().analyze(
        domain_a="neuroscience",
        domain_b="machine learning",
        papers_a=papers_a,
        papers_b=papers_b,
        count_a=50000,
        count_b=80000,
        count_inter=120,
    )
    assert corr["domain_distance"] >= 0.8
    assert corr["analogy_score"] > 0.3
    assert corr["maturity_stage"] == "white-space"
    assert len(corr["mechanism_matches"]) >= 2
    assert len(corr["bridges"]) >= 1
    assert any(n.group == "domain" for n in corr["graph_nodes"])
    assert any(n.group == "topic" for n in corr["graph_nodes"])

    claims, lim_method, contradictions = EvidenceNoveltyAgent().analyze(
        domain_a="neuroscience",
        domain_b="machine learning",
        papers_a=papers_a,
        papers_b=papers_b,
        mechanism_matches=corr["mechanism_matches"],
    )
    assert len(claims) >= 3
    assert len(lim_method) >= 1
    assert lim_method[0].source_domain == "neuroscience"
    assert lim_method[0].target_domain == "machine learning"

    opps = HypothesisSynthesisAgent().synthesize(
        domain_a="neuroscience",
        domain_b="machine learning",
        domain_distance=corr["domain_distance"],
        analogy_score=corr["analogy_score"],
        white_space_novelty=corr["white_space_novelty"],
        opportunity_score=corr["opportunity_score"],
        maturity_stage=corr["maturity_stage"],
        intersection_count=120,
        mechanism_matches=corr["mechanism_matches"],
        bridges=corr["bridges"],
        lim_method_pairs=lim_method,
        intersection_papers=[],
    )
    assert len(opps) >= 1
    assert opps[0].supporting_papers_a
    assert opps[0].supporting_papers_b


def test_pure_python_tfidf_rosetta_and_skeptic():
    from app.cross_domain.critic import build_deterministic_rosetta, evaluate_skeptic_deterministic
    from app.cross_domain.models import MechanismMatch
    from app.cross_domain.text_math import TTLCache, compute_tfidf_vectors, simple_cluster_docs, sparse_cosine

    vecs = compute_tfidf_vectors([
        "synaptic plasticity adaptive learning cortical neurons",
        "weight update gradient adaptive learning neural network",
        "coral reef thermal bleaching ocean acidification",
    ])
    assert len(vecs) == 3
    assert sparse_cosine(vecs[0], vecs[1]) > sparse_cosine(vecs[0], vecs[2])
    labels, terms = simple_cluster_docs(vecs, k=2)
    assert len(labels) == 3 and len(terms) == 2

    cache = TTLCache(ttl_seconds=60)
    cache.set("k", 42)
    assert cache.get("k") == 42

    mm = [
        MechanismMatch(
            mechanism_id="adaptive_plasticity",
            label="Adaptive Plasticity & Learning",
            description="Systems that adjust internal weights from error signals.",
            domain_a_score=0.7,
            domain_b_score=0.8,
            bridge_strength=0.75,
            matched_terms_a=["synaptic", "plasticity"],
            matched_terms_b=["gradient descent", "weight update"],
            paper_a_ids=["p1", "p2"],
            paper_b_ids=["p3", "p4"],
        )
    ]
    rosetta = build_deterministic_rosetta("neuroscience", "machine learning", mm)
    assert len(rosetta) == 1
    assert rosetta[0].where_it_breaks

    verdict = evaluate_skeptic_deterministic(
        "neuroscience", "machine learning", 0.9, 0.7, 100, "white-space", mm, [], [], [], []
    )
    assert verdict.verdict in ("Strong Isomorphism", "Promising — Needs Test", "Weak Metaphor")
    assert 0.0 <= verdict.rigor_score <= 1.0


def test_single_topic_radar_diversity_excludes_own_group():
    from app.cross_domain.mechanisms import infer_domain_group
    from app.cross_domain.models import DomainSignature
    from app.cross_domain.radar import _select_guided_diverse_targets as _select_diverse_targets

    assert infer_domain_group("vector embeddings") == "computer_science"
    assert infer_domain_group("large language models") == "computer_science"
    assert infer_domain_group("CRISPR gene editing") == "life_sciences"
    assert infer_domain_group("solid-state batteries") == "energy"

    sig = DomainSignature(
        domain="vector embeddings",
        paper_count=10,
        mechanism_scores={
            "sparse_representation": 0.9,
            "memory_retrieval": 0.8,
            "adaptive_plasticity": 0.6,
        },
    )
    targets = _select_diverse_targets("vector embeddings", sig, [], max_results=5)
    assert len(targets) >= 5
    groups = [t["group"] for t in targets]
    # Strict diversity: max 1 target per discipline group, and NEVER same group as seed!
    assert len(groups) == len(set(groups))
    assert "computer_science" not in groups


def test_rules_specificity_rating_and_unique_names():
    from app.cross_domain.models import MechanismMatch
    from app.cross_domain.rules import compute_5_axis_rating, is_bridge_specific_enough, pick_unique_emergent_name

    # Purely generic single-word overlap must fail specificity gate
    weak = [
        MechanismMatch(
            mechanism_id="network_topology",
            label="Graph Topology & Connectivity",
            description="",
            domain_a_score=0.2,
            domain_b_score=0.2,
            bridge_strength=0.2,
            matched_terms_a=["network"],
            matched_terms_b=["network"],
            paper_a_ids=["a1"],
            paper_b_ids=["b1"],
        )
    ]
    passed, _ = is_bridge_specific_enough(weak, sem_score=0.05)
    assert not passed

    # Specific multi-term match must pass and produce unique non-redundant names
    strong = [
        MechanismMatch(
            mechanism_id="feedback_homeostasis",
            label="Feedback Control & Homeostasis",
            description="",
            domain_a_score=0.6,
            domain_b_score=0.7,
            bridge_strength=0.65,
            matched_terms_a=["homeostasis"],
            matched_terms_b=["closed-loop", "controller"],
            paper_a_ids=["a1", "a2"],
            paper_b_ids=["b1", "b2"],
        )
    ]
    passed2, _ = is_bridge_specific_enough(strong, sem_score=0.1)
    assert passed2

    used_n, used_t = set(), set()
    name = pick_unique_emergent_name("CRISPR", "control engineering", strong, used_n, used_t)
    assert name.lower().count("control") <= 1

    rating = compute_5_axis_rating(strong, 0.8, 1.0, None, 1, True, True)
    assert rating["white_space"] == 0.5  # Neutral when unverified — never fake 1.0!
    assert 0.5 <= rating["overall"] <= 0.98


def test_bibtex_export_contains_real_entries():
    ws = WorkspaceSession(
        run_id="run-1",
        query="neuroscience + machine learning",
        sections=[ReportSection(title="Summary", content="Test summary", type="summary")],
        raw_papers=[
            {
                "id": "openalex:W1",
                "title": "Synaptic Plasticity and Learning",
                "authors": [{"name": "Jane Doe"}],
                "year": 2024,
                "journal": "Nature Neuroscience",
                "doi": "10.1038/test",
                "url": "https://doi.org/10.1038/test",
                "domain_label": "neuroscience",
            }
        ],
    )
    bib = ExportService.export(ws, "bibtex")
    assert "@article{" in bib
    assert "title = {Synaptic Plasticity and Learning}" in bib
    assert "author = {Jane Doe}" in bib
    assert "doi = {10.1038/test}" in bib


def test_health_and_validation_endpoints():
    import asyncio

    async def _run():
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            r = await client.get("/health")
            assert r.status_code == 200
            assert r.json()["status"] == "healthy"

            r_bad = await client.post("/api/v1/workflow/run", json={"query": "   "})
            assert r_bad.status_code == 400

    asyncio.run(_run())


def test_deterministic_mode_honors_none_provider(monkeypatch):
    import asyncio
    from types import SimpleNamespace
    import httpx
    from app.cross_domain.critic import _try_llm_enhance
    from app.cross_domain.radar import _optional_llm_polish_cards

    monkeypatch.setenv("GEMINI_API_KEY", "should-not-be-used")
    monkeypatch.setenv("OPENAI_API_KEY", "should-not-be-used")

    def _boom(*args, **kwargs):
        raise AssertionError("LLM HTTP client must not be constructed when llm_provider='none'")

    monkeypatch.setattr(httpx, "AsyncClient", _boom)

    dummy_card = SimpleNamespace(
        id="poss_test",
        target_domain="ecology",
        shared_mechanisms=[],
        seed_paper_title="A",
        target_paper_title="B",
        opportunity_score=0.7,
    )
    assert asyncio.run(_try_llm_enhance("a", "b", [], [], [], 0, llm_provider="none")) is None
    assert asyncio.run(_optional_llm_polish_cards("a", [dummy_card], llm_provider="none", llm_api_key=None)) is False
