"""
Keeps later ideas out of a run that pretends to be in the past.

Papers carry a date, but words do not: a model remembers what came after the cutoff,
and our own field names are modern. The list below is dated by hand and is not complete,
so a second model call looks over the answers as well (see `historian_prompt`).
"""

import json
import re
from typing import Any, Dict, List, Optional, Set

# Pattern -> about when the idea or its name came into use among researchers.
_FIRST_USED: Dict[str, int] = {
    # Computing and learning machines
    r"software": 1958,
    r"machine learning": 1959,
    r"artificial intelligence": 1955,
    r"computer science": 1959,
    r"perceptrons?": 1957,
    r"back-?\s?propagat\w*": 1974,
    r"convolutional": 1980,
    r"deep (?:neural|learning|net\w*)": 1986,
    r"recurrent neural": 1982,
    r"hopfield": 1982,
    r"long short-term": 1997,
    r"support vector": 1992,
    r"random forests?": 1995,
    r"large language models?|language models?": 1980,
    r"generative adversarial": 2014,
    r"attention mechanisms?": 2014,
    r"federated learning": 2016,
    r"reinforcement learning": 1961,
    r"artificial neural net\w*": 1960,
    r"catastrophic (?:forgetting|interference)": 1989,
    r"expert systems?": 1965,
    r"computer vision": 1966,
    r"hidden markov": 1966,
    r"kalman": 1960,
    r"fuzzy (?:logic|sets?)": 1965,
    r"bayesian networks?": 1985,
    r"compress(?:ed|ive) sensing": 2004,
    r"neuromorphic": 1989,
    r"memristors?": 1971,
    r"integrated circuits?|microchips?|semiconductor chips?": 1958,
    r"microprocessors?": 1971,
    r"gpus?|graphics processing": 1999,
    r"digital (?:trails?|twins?|platforms?)": 1990,
    r"internet": 1983,
    r"cyber-?security": 1989,
    r"public[- ]key": 1976,
    r"blockchains?|smart contracts?": 1994,
    r"algorithmic governance": 2006,
    # Search and optimisation borrowed from nature
    r"genetic algorithms?|evolutionary (?:algorithms?|computation)": 1967,
    r"simulated annealing": 1983,
    r"ant[- ]colony optimi[sz]\w*": 1991,
    r"particle swarm": 1995,
    r"swarm (?:intelligence|robotics)": 1989,
    r"artificial immune": 1986,
    # Life sciences
    r"long-term potentiation": 1973,
    r"spike-timing": 1997,
    r"optogenetic\w*": 2005,
    r"crispr": 2002,
    r"synthetic biology": 2000,
    r"microbiomes?": 1988,
    r"tissue engineering": 1987,
    r"functional mri|fmri": 1990,
    r"biofeedback": 1969,
    r"place cells?": 1971,
    # Physics, materials and engineering
    r"lasers?": 1959,
    r"quantum comput\w*": 1980,
    r"quantum error correction": 1995,
    r"spin glass\w*": 1970,
    r"self-organi[sz]ed criticality": 1987,
    r"fractals?": 1975,
    r"chaos theory": 1975,
    r"small-world|scale-free networks?": 1998,
    r"metamaterials?": 1999,
    r"nanotechnology": 1974,
    r"carbon nanotubes?": 1991,
    r"graphene": 1987,
    r"microfluidics?": 1990,
    r"additive manufacturing|3d[- ]print\w*": 1981,
    r"plate tectonics?": 1967,
    # Society
    r"behaviou?ral economics": 1979,
    r"supply chains?": 1982,
    r"precision agriculture": 1990,
}
_LATER = [(re.compile(rf"\b(?:{pattern})\b", re.IGNORECASE), year) for pattern, year in _FIRST_USED.items()]
# Comparing the period with "modern algorithms" gives away that the writer lives later.
_LOOKING_BACK = re.compile(
    r"\b(?:modern|contemporary|present-day|current|today's)\s+(?:day\s+)?(?:\w+\s+)?"
    r"(?:algorithms?|computing|computers?|machines?|models?|ai|networks?)\b",
    re.IGNORECASE,
)
_YEAR_MENTION = re.compile(r"(?:\b(?:in|since|by|from|until|of|around)\s+|\()((?:19|20)\d\d)\b", re.IGNORECASE)
_HYPHENS = str.maketrans("\u2010\u2011\u2012\u2013\u2019", "----'")


def later_ideas(text: str, max_year: Optional[int], *topics: str) -> List[str]:
    """Everything in the text that belongs after the cutoff. The visitor's own topics never count."""
    if not max_year or not text:
        return []
    text = text.translate(_HYPHENS)
    for topic in filter(None, topics):
        text = re.sub(re.escape(topic.translate(_HYPHENS)), " ", text, flags=re.IGNORECASE)
    found = [m.group(0) for pattern, year in _LATER if year > max_year and (m := pattern.search(text))]
    found += [m.group(0) for m in _LOOKING_BACK.finditer(text)]
    found += [m.group(1) for m in _YEAR_MENTION.finditer(text) if int(m.group(1)) > max_year]
    return found


def year_rule(max_year: Optional[int]) -> str:
    """The instruction for a model. Answers are still checked, because models forget it."""
    if not max_year:
        return ""
    return (
        f"It is the year {max_year}. You know nothing discovered later. "
        f"Do not use names, methods or results that did not exist by {max_year}, and do not compare with later ones. "
        "Write as a researcher of that year would in a letter to a colleague: everyday words, and only instruments, machines and "
        "materials a laboratory had then. If you know the later name of an idea, do not use it; describe what it does instead. "
        "A historian will check every line and throw out any that names something later.\n"
    )


def after_cutoff(row: Dict[str, Any], max_year: Optional[int], *topics: str) -> List[str]:
    """Later ideas in any text of one answer."""
    return [idea for value in row.values() if isinstance(value, str) for idea in later_ideas(value, max_year, *topics)]


def historian_prompt(rows: List[Dict[str, Any]], max_year: int, topic: str) -> str:
    """Ask for later ideas only. As a single task, models do this far better than while writing."""
    lines = {i: " | ".join(v for v in row.values() if isinstance(v, str)) for i, row in enumerate(rows)}
    return (
        f"You are a historian of science checking a text that must read as if written in {max_year}. For each numbered line, "
        f"find names, concepts, methods or devices that researchers did not yet have by the end of {max_year}. Judge the idea and "
        "its name, not the wording. Ideas already known by then are fine, even if they became famous later. Predictions of "
        f"something new are fine when described in words of the time. The term '{topic}' itself is always fine.\n"
        f"Lines: {json.dumps(lines)}\n"
        'Return strict JSON: {"later": [{"line": int, "phrase": str, "first_known": year as int}]}. Leave out lines that are fine.'
    )


# Long-known ideas that models tend to date by their later fame
_KNOWN_SINCE = {
    "boolean algebra": 1847, "natural selection": 1858, "conditioned reflex": 1903, "vacuum tube": 1904, "negative feedback": 1927,
    "turing machine": 1936, "game theory": 1944, "transistor": 1947, "information theory": 1948, "cybernetics": 1948,
    "monte carlo": 1949, "linear programming": 1947,
}
_OLD_NAME = re.compile(
    rf"\s*({'|'.join(_KNOWN_SINCE)})(?:e?s)?(?:\s+(?:equations?|methods?|circuits?|principles?))?\s*", re.IGNORECASE
)


def _long_known(phrase: Any, max_year: int) -> bool:
    match = _OLD_NAME.fullmatch(phrase) if isinstance(phrase, str) else None
    return bool(match and _KNOWN_SINCE[match.group(1).lower()] <= max_year)


def lines_after_cutoff(reply: Any, max_year: int) -> Optional[Set[int]]:
    """The lines the historian objects to, or None when it gave no usable answer.

    Objections that its own date contradicts are ignored.
    """
    if isinstance(reply, list):  # some models leave out the outer object
        reply = reply[0] if len(reply) == 1 and isinstance(reply[0], dict) and "later" in reply[0] else {"later": reply}
    objections = reply.get("later") if isinstance(reply, dict) else None
    if not isinstance(objections, list):
        return None
    found = set()
    for item in objections:
        line, year = (item.get("line"), item.get("first_known")) if isinstance(item, dict) else (None, None)
        if str(line).isdigit() and str(year).isdigit() and int(year) > max_year and not _long_known(item.get("phrase"), max_year):
            found.add(int(line))
    return found
