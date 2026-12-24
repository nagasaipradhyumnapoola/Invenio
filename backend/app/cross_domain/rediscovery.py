"""
Rediscovery test: hide everything after a chosen year, then check whether the agents
still point at the field a known breakthrough came from.

A pass shows that the evidence existed and was ranked highly. The field list and the
LLMs are modern, so it does not prove the discovery would have been made at the time.
"""

from math import comb
from typing import Any, List, Optional

from pydantic import BaseModel, Field

from app.cross_domain.atlas_expanded import EXPANDED_ATLAS
from app.cross_domain.radar import InterdisciplinaryRadar

TOP_N = 5


class RediscoveryCase(BaseModel):
    id: str
    topic: str
    cutoff_year: int
    breakthrough: str
    breakthrough_year: int
    expected_fields: List[str]
    future_terms: List[str] = Field(default_factory=list, description="Wording that did not exist by the cutoff")


class EvidencePaper(BaseModel):
    title: str
    year: int
    url: str


class RediscoveryResult(BaseModel):
    case: RediscoveryCase
    passed: bool
    rank: Optional[int]
    matched_field: Optional[str]
    top_fields: List[str]
    evidence: List[EvidencePaper]
    future_terms: List[str]
    chance_of_passing_randomly: float
    agent_basis: dict


CASES: List[RediscoveryCase] = [
    RediscoveryCase(
        id="neural-networks", topic="machine learning", cutoff_year=1955,
        breakthrough="The perceptron and neural networks", breakthrough_year=1958,
        expected_fields=["neuroscience", "neurophysiology", "nervous system", "neurology", "brain"],
        future_terms=["backpropagation", "deep learning", "perceptron"],
    ),
    RediscoveryCase(
        id="genetic-algorithms", topic="optimization methods", cutoff_year=1970,
        breakthrough="Genetic algorithms", breakthrough_year=1975,
        expected_fields=["evolutionary biology", "genetics", "natural selection"],
        future_terms=["genetic algorithm", "simulated annealing"],
    ),
    RediscoveryCase(
        id="neocognitron", topic="image recognition", cutoff_year=1975,
        breakthrough="The neocognitron, ancestor of convolutional networks", breakthrough_year=1980,
        expected_fields=["vision science", "visual cortex", "neuroscience", "neurophysiology"],
        future_terms=["neocognitron", "convolutional network", "deep learning"],
    ),
    RediscoveryCase(
        id="simulated-annealing", topic="combinatorial optimization", cutoff_year=1980,
        breakthrough="Simulated annealing", breakthrough_year=1983,
        expected_fields=["statistical physics", "statistical mechanics", "metallurgy", "condensed matter"],
        future_terms=["simulated annealing", "ant colony optimization"],
    ),
    RediscoveryCase(
        id="ant-colony-optimization", topic="combinatorial optimization", cutoff_year=1988,
        breakthrough="Ant colony optimization", breakthrough_year=1992,
        expected_fields=["ant colony", "social insects", "entomology", "ants"],
        future_terms=["ant colony optimization", "swarm intelligence"],
    ),
    RediscoveryCase(
        id="artificial-immune-systems", topic="computer security", cutoff_year=1990,
        breakthrough="Artificial immune systems for intrusion detection", breakthrough_year=1994,
        expected_fields=["immunology", "immune system"],
        future_terms=["artificial immune system", "negative selection algorithm"],
    ),
]


def get_case(case_id: str) -> Optional[RediscoveryCase]:
    return next((c for c in CASES if c.id == case_id), None)


def _matches(case: RediscoveryCase, field: str) -> bool:
    return any(name in field.lower() for name in case.expected_fields)


def _chance(case: RediscoveryCase) -> float:
    """Chance that TOP_N random picks from the field list include an expected field."""
    total = len(EXPANDED_ATLAS)
    right = sum(_matches(case, entry["domain"]) for entry in EXPANDED_ATLAS)
    return round(1 - comb(total - right, TOP_N) / comb(total, TOP_N), 3)


def grade(case: RediscoveryCase, result: Any) -> RediscoveryResult:
    cards = result.possibilities
    rank = next((i for i, c in enumerate(cards, 1) if _matches(case, c.target_domain)), None)
    hit = cards[rank - 1] if rank else None
    evidence = [
        EvidencePaper(title=p.title, year=p.year, url=p.url)
        for p in (hit.target_papers if hit else [])
        if p.year is not None and p.year <= case.cutoff_year
    ]
    written = " ".join(
        text for c in cards for text in (
            c.target_domain, c.emergent_topic_name, c.headline, c.why_it_connects, c.how_it_works,
            c.what_it_could_become, c.research_question,
        )
    ).lower()
    return RediscoveryResult(
        case=case,
        passed=bool(rank and rank <= TOP_N and evidence),
        rank=rank,
        matched_field=hit.target_domain if hit else None,
        top_fields=[c.target_domain for c in cards[:TOP_N]],
        evidence=evidence,
        future_terms=[t for t in case.future_terms if t in written],
        chance_of_passing_randomly=_chance(case),
        agent_basis=result.agent_basis,
    )


async def run_case(
    case: RediscoveryCase, llm_provider: Optional[str] = None, llm_api_key: Optional[str] = None
) -> RediscoveryResult:
    result = await InterdisciplinaryRadar().explore(
        topic=case.topic, max_year=case.cutoff_year, llm_provider=llm_provider, llm_api_key=llm_api_key
    )
    return grade(case, result)
