"""The five discovery agents: problem, field scouts, translator, predictor, skeptic."""

import asyncio
import json

import pytest

from app.cross_domain import discovery_agents as da
from app.cross_domain import radar
from app.cross_domain.agents import build_domain_signature
from app.research.models import Paper


def _paper(pid, title, abstract="", year=1950, keywords=()):
    return Paper(id=pid, title=title, abstract=abstract, authors=[], journal="", year=year, doi="",
                 url=f"https://example.org/{pid}", citation_count=1, keywords=list(keywords), source="openalex")


SEED = [_paper("s1", "Machines that learn", "A machine improves with training.")]
NEURO = [
    _paper("n1", "Learning in the nervous system", "Neurons change their connections with training and conditioning."),
    _paper("n2", "Memory and nervous conduction", "Synaptic change in the nervous system."),
]


class FakeLLM:
    """Answers per agent name; None means that agent failed."""

    def __init__(self, answers):
        # By default the check for later ideas finds nothing
        self.answers, self.prompts = {"historian": {"later": []}, **answers}, {}

    async def ask(self, agent, prompt):
        self.prompts[agent] = prompt
        return self.answers.get(agent)


def _frame(topic="machine learning", llm=None, max_year=1955):
    return asyncio.run(da.frame_problem(topic, SEED, [], build_domain_signature(topic, SEED), max_year, llm))


def _scout(topic, limit=16, llm=None, max_year=1955):
    frame = _frame(topic, max_year=max_year)
    return asyncio.run(da.scout_fields(topic, frame, [], [], limit, max_year, llm))


# ── Problem agent ───────────────────────────────────────────

def test_problem_comes_from_what_the_topic_is_for():
    frame = _frame()
    assert frame.basis == "rules"
    assert frame.needs[0].function == "adaptive_plasticity"
    assert frame.needs[0].statement.endswith("?")


def test_llm_problem_is_used_but_unknown_functions_are_dropped():
    llm = FakeLLM({"problem": {"needs": [
        {"statement": "Machines cannot learn from examples", "function": "adaptive_plasticity"},
        {"statement": "Nonsense", "function": "not_a_function"},
    ]}})
    frame = _frame(llm=llm)
    assert frame.basis == "llm"
    assert [n.statement for n in frame.needs] == ["Machines cannot learn from examples"]
    assert "1955" in llm.prompts["problem"]


@pytest.mark.parametrize("answer", [None, {}, {"needs": "oops"}, {"needs": [{"statement": 3}]}])
def test_bad_llm_problem_falls_back_to_rules(answer):
    assert _frame(llm=FakeLLM({"problem": answer})).basis == "rules"


# ── Field scouts ────────────────────────────────────────────

def test_scout_picks_neuroscience_for_machine_learning():
    fields = [t.field for t in _scout("machine learning")]
    assert "neuroscience" in fields[:5]
    assert "machine learning" not in fields


def test_scout_stays_out_of_the_seed_group_and_keeps_first_picks_diverse():
    targets = _scout("vector embeddings", limit=5, max_year=None)
    groups = [t.group for t in targets]
    assert len(groups) == 5 == len(set(groups))
    assert "computer_science" not in groups


def test_scout_ignores_software_products_and_whole_faculties():
    assert da.is_searchable_field("astroinformatics")
    assert da.is_searchable_field("cellular neuroscience")
    for name in ("apache mahout", "backpropagation", "medicine", "Physics and Astronomy", "social sciences"):
        assert not da.is_searchable_field(name), name


def test_scout_queries_have_no_loose_or():
    assert not any(" OR " in t.query for t in _scout("machine learning", max_year=None))


def test_old_cutoffs_use_the_names_of_the_time():
    old = next(t for t in _scout("machine learning") if t.field == "neuroscience")
    new = next(t for t in _scout("machine learning", max_year=None) if t.field == "neuroscience")
    assert "nervous system" in old.query
    assert "neuroscience" in new.query


def test_llm_scout_fields_come_first_and_own_field_is_dropped():
    llm = FakeLLM({"scout": {"fields": [
        {"field": "Beekeeping", "known_solution": "Hives share findings by dancing",
         "function": "decentralized_swarm", "search_terms": "honey bee dance"},
        {"field": "machine learning", "known_solution": "x", "function": "adaptive_plasticity", "search_terms": "y"},
    ]}})
    targets = _scout("machine learning", llm=llm)
    assert targets[0].field == "beekeeping"
    assert targets[0].query == "honey bee dance"
    assert targets[0].channel == "llm_scout"
    assert "machine learning" not in [t.field for t in targets]


# ── Evidence gate ───────────────────────────────────────────

def test_only_papers_about_the_field_count():
    target = next(t for t in _scout("machine learning") if t.field == "neuroscience")
    off = _paper("x", "Artificial intelligence in library science", "Training librarians.")
    assert [p.id for p in da.on_field_papers(target, NEURO + [off], 1955)] == ["n1", "n2"]


def test_cutoff_drops_later_and_undated_papers():
    target = next(t for t in _scout("machine learning") if t.field == "neuroscience")
    late = _paper("late", "Nervous system learning", year=1990)
    undated = _paper("undated", "Nervous system learning", year=None)
    assert da.on_field_papers(target, [late, undated], 1955) == []


# ── Translator, predictor, skeptic ──────────────────────────

CARD = {"id": "c1", "field": "neuroscience", "problem": "learning", "seed_ids": {"s1"}, "target_ids": {"n1", "n2"},
        "papers": NEURO + SEED}


def _brief():
    return da.CardBrief(**CARD)


def test_translation_rows_need_a_supplied_paper():
    row = {"card_id": "c1", "seed_concept": "unit", "field_concept": "neuron", "explanation": "e", "where_it_breaks": "w"}
    llm = FakeLLM({"translator": {"rows": [{**row, "paper_ids": ["n1", "made-up"]}, {**row, "paper_ids": ["made-up"]}]}})
    out = asyncio.run(da.translate("machine learning", [_brief()], 1955, llm))
    assert len(out["c1"]) == 1
    assert out["c1"][0].concept_b == "neuron"
    assert out["c1"][0].paper_ids == ["n1"]


def test_prediction_needs_a_target_field_paper():
    item = {"card_id": "c1", "new_field": "Neural networks", "prediction": "p", "first_experiment": "e", "falsifier": "f"}
    good = FakeLLM({"predictor": {"items": [{**item, "paper_ids": ["n1"]}]}})
    seed_only = FakeLLM({"predictor": {"items": [{**item, "paper_ids": ["s1"]}]}})
    assert asyncio.run(da.predict("ml", [_brief()], 1955, good))["c1"].basis == "llm"
    assert asyncio.run(da.predict("ml", [_brief()], 1955, seed_only)) == {}


def test_rule_based_prediction_is_labelled_and_plain():
    p = da.rule_prediction("machine learning", "neuroscience", "How can a system learn?", NEURO)
    assert p.basis == "rules"
    assert p.new_field == "Neuroscience-inspired machine learning"
    assert p.first_experiment and p.falsifier and p.paper_ids == ["n1", "n2"]


def test_skeptic_can_lower_but_not_raise_a_verdict():
    assert da.lower_verdict("Strong Isomorphism", "weak") == "Weak Metaphor"
    assert da.lower_verdict("Weak Metaphor", "strong") == "Weak Metaphor"
    assert da.lower_verdict("Strong Isomorphism", "gibberish") == "Strong Isomorphism"


def test_llm_session_survives_failures_and_stops_at_its_deadline(monkeypatch):
    calls = []

    async def _boom(*args, **kwargs):
        calls.append(1)
        raise RuntimeError("provider down")

    monkeypatch.setattr(da, "complete_json", _boom)
    assert asyncio.run(da.LLMSession("gemini", "k", budget_seconds=30).ask("problem", "p")) is None
    assert len(calls) == 1
    assert asyncio.run(da.LLMSession("gemini", "k", budget_seconds=0).ask("problem", "p")) is None
    assert len(calls) == 1


# ── Whole radar, no network ─────────────────────────────────

def _offline_radar(monkeypatch, llm=None):
    queries = []

    async def _search(query, limit=10, max_year=None, prefer_epmc=False, use_crossref=True):
        queries.append(query)
        if query == "machine learning":
            return SEED, None, {"openalex": 1}
        if query.startswith("nervous system"):
            return NEURO, 40, {"openalex": 2}
        return [_paper("z", "Bookkeeping forms")], 3, {"openalex": 1}

    async def _forbidden(*args, **kwargs):
        raise AssertionError("Wikipedia is modern and must not be used with a cutoff year")

    async def _empty(*args, **kwargs):
        return []

    monkeypatch.setattr(radar, "guided_multi_source_search", _search)
    monkeypatch.setattr(radar, "fetch_wikipedia_summary", _forbidden)
    monkeypatch.setattr(radar, "fetch_wikipedia_links", _forbidden)
    monkeypatch.setattr(radar, "fetch_intersection_trend", _empty)
    monkeypatch.setattr(radar, "find_shared_citations", _empty)
    monkeypatch.setattr(radar, "open_llm_session", lambda *a, **k: llm)
    engine = radar.InterdisciplinaryRadar()
    monkeypatch.setattr(engine.scout, "discover_swanson_bridges", _empty)
    return engine, queries


def test_radar_links_1955_machine_learning_to_neuroscience(monkeypatch):
    engine, _ = _offline_radar(monkeypatch)
    result = asyncio.run(engine.explore("machine learning", max_year=1955))
    assert [c.target_domain for c in result.possibilities] == ["neuroscience"]
    card = result.possibilities[0]
    assert card.prediction.basis == "rules"
    assert "not a prediction" in card.what_it_could_become.lower()
    assert card.problem_solved == result.problem_frame.needs[0].statement
    assert len(result.rejected_candidates) >= 5
    assert set(result.agent_basis.values()) == {"rules"}
    assert not result.llm_enhanced


def test_radar_uses_all_five_llm_agents(monkeypatch):
    class Scripted(FakeLLM):
        async def ask(self, agent, prompt):
            self.prompts[agent] = prompt
            cid = radar.card_id("machine learning", "neuroscience")
            return {
                "problem": {"needs": [{"statement": "Machines need rules by hand", "function": "adaptive_plasticity"}]},
                "scout": {"fields": []},
                "historian": {"later": []},
                "translator": {"rows": [{"card_id": cid, "seed_concept": "adjustable weight", "field_concept": "synapse",
                                         "explanation": "both change", "where_it_breaks": "timing", "paper_ids": ["n1"]}]},
                "predictor": {"items": [{"card_id": cid, "new_field": "Artificial nerve nets", "prediction": "Nets learn.",
                                         "first_experiment": "Build one", "falsifier": "No gain", "paper_ids": ["n2"]}]},
                "skeptic": {"reviews": [{"card_id": cid, "keep": True, "verdict": "weak", "problems": ["Timing differs"]}]},
            }[agent]

    llm = Scripted({})
    engine, _ = _offline_radar(monkeypatch, llm)
    result = asyncio.run(engine.explore("machine learning", max_year=1955))
    card = result.possibilities[0]
    assert set(llm.prompts) == {"problem", "translator", "predictor", "skeptic", "scout", "historian"}
    assert card.emergent_topic_name == "Artificial nerve nets"
    assert card.rosetta_stone[0].concept_b == "synapse"
    assert card.skeptic_verdict.verdict == "Weak Metaphor"
    assert "Timing differs" in card.skeptic_verdict.critiques
    assert result.llm_enhanced
    assert result.agent_basis["scout"] == "rules"  # it proposed nothing usable
    assert result.agent_basis["predictor"] == "llm"


def test_radar_drops_what_the_skeptic_rejects(monkeypatch):
    cid = radar.card_id("machine learning", "neuroscience")
    llm = FakeLLM({"skeptic": {"reviews": [{"card_id": cid, "keep": False, "problems": ["Only shares a word"]}]}})
    engine, _ = _offline_radar(monkeypatch, llm)
    result = asyncio.run(engine.explore("machine learning", max_year=1955))
    assert result.possibilities == []
    assert any(r["domain"] == "neuroscience" and "Only shares a word" in r["reason"] for r in result.rejected_candidates)


# ── Reasoning shown to the researcher ───────────────────────

def _run_stream(offline):
    engine, _ = offline

    async def _collect():
        return [e async for e in engine.explore_stream("machine learning", max_year=1955)]

    return asyncio.run(_collect())


def test_every_agent_explains_itself(monkeypatch):
    events = _run_stream(_offline_radar(monkeypatch))
    result = events[-1][1]
    chain = {s.step_id: s for s in result.execution_chain}
    assert set(chain) == {
        "analyze_seed", "frame_problem", "plan_search", "guided_search", "score_and_prune", "translate", "predict", "skeptic",
    }
    for step in chain.values():
        assert step.thoughts, step.step_id
        assert all(t.text for t in step.thoughts)
    for step_id in ("frame_problem", "plan_search", "score_and_prune", "predict", "skeptic"):
        assert all(t.because for t in chain[step_id].thoughts if t.kind in ("decided", "ruled_out")), step_id


def test_scoring_explains_each_field_it_kept_or_dropped(monkeypatch):
    result = _run_stream(_offline_radar(monkeypatch))[-1][1]
    thoughts = next(s for s in result.execution_chain if s.step_id == "score_and_prune").thoughts
    kept = {t.field for t in thoughts if t.kind == "decided"}
    dropped = {t.field for t in thoughts if t.kind == "ruled_out"}
    assert kept == {c.target_domain for c in result.possibilities}
    assert dropped == {r["domain"] for r in result.rejected_candidates}
    assert all(t.papers for t in thoughts if t.kind == "decided")


def test_search_reports_fields_as_they_finish(monkeypatch):
    events = _run_stream(_offline_radar(monkeypatch))
    live = [p for kind, p in events if kind == "step" and p.step_id == "guided_search" and p.status == "running"]
    counts = [len(p.thoughts) for p in live]
    assert counts[0] == 0 and counts == sorted(counts) and counts[-1] > 1


def test_rule_based_agents_do_not_claim_to_use_ai(monkeypatch):
    result = _run_stream(_offline_radar(monkeypatch))[-1][1]
    assert {s.basis for s in result.execution_chain if s.step_id in ("frame_problem", "translate", "predict", "skeptic")} == {"rules"}


def test_skeptic_says_what_speaks_for_an_idea_as_well_as_against(monkeypatch):
    result = _run_stream(_offline_radar(monkeypatch))[-1][1]
    verdict = result.possibilities[0].skeptic_verdict
    thought = next(s for s in result.execution_chain if s.step_id == "skeptic").thoughts[0]
    assert verdict.critiques[0] in thought.because
    assert not verdict.strengths or verdict.strengths[0] in thought.because
    assert thought.papers


def test_fields_chosen_for_the_same_reason_are_explained_once():
    from app.cross_domain import reasoning

    targets = [
        da.FieldTarget(field=f, group=f, channel="atlas", query=f, function="adaptive_plasticity", because=why)
        for f, why in (("immunology", "same"), ("ecology", "other"), ("neuroscience", "same"))
    ]
    thoughts = reasoning.scouting(targets)
    assert [(t.text, t.because) for t in thoughts] == [("Search immunology and neuroscience.", "same"), ("Search ecology.", "other")]


def test_a_silent_llm_is_not_reported_as_a_missing_key(monkeypatch):
    def predictor_summary(llm):
        result = _run_stream(_offline_radar(monkeypatch, llm))[-1][1]
        return next(s for s in result.execution_chain if s.step_id == "predict").summary

    assert "AI key" in predictor_summary(None)
    failed = predictor_summary(FakeLLM({}))
    assert "AI key" not in failed
    assert "did not give a usable answer" in failed


def test_a_refused_llm_call_logs_the_status_but_not_the_key(monkeypatch, caplog):
    import httpx

    async def _busy(*args, **kwargs):
        request = httpx.Request("POST", "http://llm.test/v1/chat/completions")
        raise httpx.HTTPStatusError("busy", request=request, response=httpx.Response(429, request=request))

    monkeypatch.setattr(da, "complete_json", _busy)
    session = da.LLMSession("openai", "secret-key", budget_seconds=30)
    with caplog.at_level("WARNING"):
        assert asyncio.run(session.ask("translator", "hi")) is None
    assert "429" in caplog.text
    assert "secret-key" not in caplog.text


def test_an_llm_field_does_not_push_out_the_known_field_of_the_same_discipline():
    # What a real model answered for 1955
    named = ["neurophysiology", "materials science", "vacuum tube technology", "radar technology", "phonetics", "music theory", "endocrinology"]
    llm = FakeLLM({"scout": {"fields": [
        {"field": f, "known_solution": "it adapts", "function": "adaptive_plasticity", "search_terms": f"{f} change"} for f in named
    ]}})
    functions = ["adaptive_plasticity", "signal_propagation", "sparse_representation", "feedback_homeostasis"]
    frame = da.ProblemFrame(needs=[da.Need(statement=f, function=f) for f in functions])
    targets = asyncio.run(da.scout_fields("machine learning", frame, [], [], 16, 1955, llm))
    fields = [t.field for t in targets]
    assert "neurophysiology" in fields
    assert "neuroscience" in fields


def test_a_known_field_named_by_the_llm_keeps_its_tested_search():
    def query_for_neuroscience(llm):
        targets = asyncio.run(da.scout_fields("machine learning", _frame(), [], [], 16, 1955, llm))
        return next(t.query for t in targets if t.field == "neuroscience")

    llm = FakeLLM({"scout": {"fields": [{
        "field": "Neuroscience", "known_solution": "cells that fire together wire together",
        "function": "adaptive_plasticity", "search_terms": "Hebbian rule",
    }]}})
    assert query_for_neuroscience(llm) == query_for_neuroscience(None)


def test_the_skeptic_judges_the_papers_and_not_the_scouts_guess():
    llm = FakeLLM({})
    brief = _brief().model_copy(update={"question": "How can a system learn?", "known_solution": "Innate reflexes do it"})
    asyncio.run(da.review("machine learning", [brief], {}, 1955, llm))
    prompt = llm.prompts["skeptic"]
    assert "How can a system learn?" in prompt
    assert "Innate reflexes" not in prompt
    # What the papers show is written before the verdict, so the verdict follows from it
    assert prompt.index('"papers_show"') < prompt.index('"keep"')


def test_the_skeptic_gets_the_question_behind_each_idea(monkeypatch):
    llm = FakeLLM({})
    engine, _ = _offline_radar(monkeypatch, llm)
    asyncio.run(engine.explore("machine learning", max_year=1955))
    assert da.FUNCTIONS["adaptive_plasticity"]["ask"] in llm.prompts["skeptic"]


def test_the_agents_can_tell_which_papers_come_from_the_other_field():
    brief = _brief()
    shown = json.loads(da._briefs_json([brief]))[0]
    assert {p["id"] for p in shown["papers_from_the_other_field"]} <= brief.target_ids
    assert {p["id"] for p in shown["papers_from_the_topic"]} <= brief.seed_ids
    assert shown["papers_from_the_other_field"]


def test_every_need_gets_fields_searched_and_not_only_the_first():
    functions = ["feedback_homeostasis", "immune_anomaly", "network_topology", "adaptive_plasticity"]
    frame = da.ProblemFrame(needs=[da.Need(statement="x", function=f) for f in functions], basis="llm")
    picked = asyncio.run(da.scout_fields("computer security", frame, [], [], 16, 1990, None))
    assert "immunology" in {t.field for t in picked}
    for function in functions:
        assert any(t.function == function for t in picked), function
    assert len(picked) == len({t.field for t in picked}) == 16
