"""Plain-language reasoning each agent shows the researcher, built only from what it really used."""

from typing import Any, Dict, List, Literal, Optional, Sequence

from pydantic import BaseModel, Field

from app.cross_domain.discovery_agents import FieldTarget, ProblemFrame
from app.cross_domain.models import DomainSignature
from app.research.models import Paper

PLAIN_VERDICTS = {
    "Strong Isomorphism": "a strong match",
    "Promising — Needs Test": "worth testing",
    "Weak Metaphor": "weak so far",
}


class PaperRef(BaseModel):
    title: str
    url: str = ""
    year: Optional[int] = None


class Thought(BaseModel):
    kind: Literal["looked", "noticed", "decided", "ruled_out"]
    text: str
    because: str = ""
    field: str = ""
    papers: List[PaperRef] = Field(default_factory=list)


def refs(papers: Sequence[Paper], limit: int = 3) -> List[PaperRef]:
    return [PaperRef(title=p.title, url=p.url or "", year=p.year) for p in papers[:limit]]


def cap(text: str) -> str:
    return text[:1].upper() + text[1:]


def count(number: int, noun: str) -> str:
    return f"{number} {noun}" if number == 1 else f"{number} {noun}s"


def reading(topic: str, papers: List[Paper], signature: DomainSignature, limitations: List[str], max_year: Optional[int]) -> List[Thought]:
    when = f" printed by {max_year}" if max_year else ""
    out = [Thought(kind="looked", text=f"Read {count(len(papers), 'paper')} on {topic}{when}.", papers=refs(papers, 4))]
    if signature.top_mechanisms:
        out.append(Thought(kind="noticed", text=f"The papers keep returning to {', '.join(signature.top_mechanisms[:3]).lower()}."))
    out += [Thought(kind="noticed", text=f"A paper states its own limit: “{text}”") for text in limitations[:3]]
    if not limitations:
        out.append(Thought(kind="noticed", text="No abstract states a limit, so I ask what the topic is for instead."))
    return out


def framing(frame: ProblemFrame) -> List[Thought]:
    return [Thought(kind="decided", text=n.statement, because=n.because) for n in frame.needs]


def scouting(targets: List[FieldTarget]) -> List[Thought]:
    by_reason: Dict[str, List[str]] = {}
    for t in targets:
        by_reason.setdefault(t.because, []).append(t.field)
    out = []
    for reason, fields in by_reason.items():
        names = " and ".join(filter(None, [", ".join(fields[:-1]), fields[-1]]))
        out.append(Thought(kind="decided", text=f"Search {names}.", because=reason))
    return out or [Thought(kind="noticed", text="I found no field that works on this.")]


def searched(target: FieldTarget, query: str, papers: List[Paper], joint: Optional[int]) -> Thought:
    known = "How much joint work exists is unknown." if joint is None else f"{joint:,} papers already join it to your topic."
    return Thought(
        kind="looked", field=target.field, text=f"{cap(target.field)}: found {count(len(papers), 'paper')}.",
        because=f"Searched for “{query}”. {known}", papers=refs(papers, 2),
    )


def kept(target: FieldTarget, need: str, evidence: List[Paper], about: int, score: float) -> Thought:
    return Thought(
        kind="decided", field=target.field, text=f"Keep {target.field}, {round(score * 100)} out of 100.",
        because=f"{len(evidence)} of its {count(about, 'paper')} deal with the same question: {need}", papers=refs(evidence),
    )


def ruled_out(field: str, reason: str) -> Thought:
    return Thought(kind="ruled_out", field=field, text=f"Drop {field}.", because=reason)


def translating(cards: Sequence[Any], by_ai: bool) -> List[Thought]:
    out: List[Thought] = []
    for card in cards:
        for row in card.rosetta_stone[:4 if by_ai else 2]:
            breaks = f" It breaks here: {row.where_it_breaks}" if row.where_it_breaks else ""
            out.append(Thought(
                kind="noticed", field=card.target_domain,
                text=f"“{row.concept_b}” in {card.target_domain} plays the part of “{row.concept_a}” in your topic.",
                because=f"{row.analogy_mapping}{breaks}",
            ))
    return out or [Thought(kind="noticed", text="No concept lines up clearly between the fields that were kept.")]


def predicting(cards: Sequence[Any]) -> List[Thought]:
    out = [
        Thought(
            kind="decided", field=c.target_domain, text=f"{c.emergent_topic_name}.",
            because=c.prediction.prediction, papers=refs([p for p in c.target_papers if p.id in set(c.prediction.paper_ids)], 2),
        )
        for c in cards if c.prediction
    ]
    return out or [Thought(kind="noticed", text="No field survived, so there is nothing to predict.")]


def doubting(cards: Sequence[Any], thrown_out: Dict[str, str]) -> List[Thought]:
    out = [ruled_out(field, reason) for field, reason in thrown_out.items()]
    for c in cards:
        verdict = c.skeptic_verdict
        against = " ".join(verdict.critiques[:2]) or "I found no objection the evidence could not answer."
        in_favour = f" In its favour: {verdict.strengths[0]}" if verdict.strengths else ""
        out.append(Thought(
            kind="decided", field=c.target_domain,
            text=f"{cap(c.target_domain)} is {PLAIN_VERDICTS.get(verdict.verdict, verdict.verdict.lower())}.",
            because=against + in_favour, papers=refs(c.target_papers, 2),
        ))
    return out or [Thought(kind="noticed", text="Nothing was left to test.")]
