"""With a cutoff year, nothing discovered later may appear in the agents' answers."""

import asyncio

import pytest

from app.cross_domain import discovery_agents as da
from app.cross_domain.year_limit import later_ideas
from tests.test_discovery_agents import NEURO, SEED, FakeLLM, _frame


@pytest.mark.parametrize("text, year", [
    ("lacks explicit error-backpropagation mechanisms", 1955),
    ("Ant-Colony Optimization", 1955),
    ("Long‑term potentiation as a cellular basis", 1955),  # non-breaking hyphen, as models write it
    ("weight updates in modern learning machines", 1955),
    ("as shown by Rosenblatt in 1958", 1955),
    ("simulated annealing", 1980),
    ("quantum error correction", 1990),
])
def test_later_ideas_are_found(text, year):
    assert later_ideas(text, year)


@pytest.mark.parametrize("text, year", [
    ("a feedback circuit of vacuum tubes strengthens connections with use", 1955),
    ("Modern Seismology", 1955),
    ("simulated annealing", 1990),
    ("backpropagation", None),
    ("a 1953 paper on 2000 rats", 1955),
])
def test_ideas_of_the_period_pass(text, year):
    assert not later_ideas(text, year)


def test_the_visitors_own_topic_is_never_called_too_modern():
    assert not later_ideas("genetic algorithms could borrow from embryology", 1955, "genetic algorithms")


def _brief():
    return da.CardBrief(id="c", field="neuroscience", problem="learning", papers=SEED + NEURO,
                        seed_ids={p.id for p in SEED}, target_ids={p.id for p in NEURO})


def _row(**changes):
    return {"card_id": "c", "seed_concept": "adjustable part", "field_concept": "synapse", "explanation": "both change",
            "where_it_breaks": "timing", "paper_ids": ["n1"], **changes}


def _prediction(**changes):
    return {"card_id": "c", "new_field": "Artificial nerve nets", "prediction": "Nets learn.", "first_experiment": "Wire one.",
            "falsifier": "It never improves.", "paper_ids": ["n1"], **changes}


def test_translator_rows_with_later_ideas_are_dropped():
    llm = FakeLLM({"translator": {"rows": [_row(where_it_breaks="no error-backpropagation"), _row()]}, "historian": {"later": []}})
    rows = asyncio.run(da.translate("machine learning", [_brief()], 1955, llm))["c"]
    assert [r.where_it_breaks for r in rows] == ["timing"]


def test_predictions_with_later_ideas_are_dropped_only_under_a_cutoff():
    llm = FakeLLM({"predictor": {"items": [_prediction(prediction="Deep learning takes over.")]}})
    assert asyncio.run(da.predict("machine learning", [_brief()], 1955, llm)) == {}
    assert asyncio.run(da.predict("machine learning", [_brief()], None, llm))


@pytest.mark.parametrize("name, later", [
    ("Deep learning", []),  # our own list knows this one
    ("Adaptive Neurocomputing", [{"line": 1, "phrase": "Adaptive Neurocomputing", "first_known": 1958}]),
])
def test_a_too_modern_name_is_replaced_and_the_prediction_stays(name, later):
    llm = FakeLLM({"predictor": {"items": [_prediction(new_field=name)]}, "historian": {"later": later}})
    kept = asyncio.run(da.predict("machine learning", [_brief()], 1955, llm))["c"]
    assert kept.prediction == "Nets learn."
    assert kept.new_field == "Neuroscience-inspired machine learning"


def test_the_historian_can_still_reject_the_content_of_a_prediction():
    llm = FakeLLM({"predictor": {"items": [_prediction()]},
                   "historian": {"later": [{"line": 0, "phrase": "something new", "first_known": 1958}]}})
    assert asyncio.run(da.predict("machine learning", [_brief()], 1955, llm)) == {}


def test_a_review_survives_but_loses_its_later_ideas():
    llm = FakeLLM({"skeptic": {"reviews": [
        {"card_id": "c", "keep": False, "verdict": "weak", "problems": ["No long-term potentiation shown", "Papers are off topic"]},
    ]}})
    review = asyncio.run(da.review("machine learning", [_brief()], {}, 1955, llm))["c"]
    assert review.keep is False
    assert review.problems == ["Papers are off topic"]


def test_fields_that_did_not_exist_yet_are_not_searched():
    llm = FakeLLM({"scout": {"fields": [
        {"field": "computational neuroscience of deep learning", "known_solution": "layers", "function": "adaptive_plasticity", "search_terms": "layers"},
    ]}})
    old = {t.field for t in asyncio.run(da.scout_fields("machine learning", _frame(), [], [], 60, 1955, llm))}
    assert "neuroscience" in old
    assert not {f for f in old if later_ideas(f, 1955)}
    assert not old & {"neuromorphic engineering", "acoustics and metamaterials", "synthetic biology"}
    now = {t.field for t in asyncio.run(da.scout_fields("machine learning", _frame(max_year=None), [], [], 60, None, None))}
    assert "neuromorphic engineering" in now


@pytest.mark.parametrize("historian, expected", [
    ({"later": []}, ["timing", "gene editing"]),
    ({"later": [{"line": 1, "phrase": "gene editing", "first_known": 2012}]}, ["timing"]),
    ({}, None),
])
def test_comparing_two_fields_also_respects_the_cutoff(monkeypatch, historian, expected):
    from app.cross_domain import critic

    prompts = []

    async def _reply(provider, key, prompt):
        prompts.append(prompt)
        if "historian of science" in prompt:
            return historian
        row = {"mechanism": "learning", "concept_a": "weight", "concept_b": "synapse", "analogy_mapping": "both change"}
        return {
            "rosetta_stone": [{**row, "where_it_breaks": "no backpropagation"}, {**row, "where_it_breaks": "timing"}, {**row, "where_it_breaks": "gene editing"}],
            "skeptic_verdict": {"critiques": ["Deep learning needs more data", "Few papers"], "strengths": [], "required_validations": []},
        }

    monkeypatch.setattr(critic, "complete_json", _reply)
    answer = asyncio.run(critic._try_llm_enhance(
        "machine learning", "neuroscience", [], [], [], None, llm_provider="openai", llm_api_key="k", max_year=1955,
    ))
    assert "1955" in prompts[0]
    if expected is None:
        assert answer is None
        return
    rows, verdict = answer
    assert [r.where_it_breaks for r in rows] == expected
    assert verdict.critiques == ["Few papers"]


@pytest.mark.parametrize("text", [
    "reinforcement learning principles", "catastrophic forgetting in learning systems",
    "weights in artificial neural networks", "biofeedback devices",
])
def test_leaks_seen_in_real_answers_are_found(text):
    assert later_ideas(text, 1955)


def test_a_second_look_removes_later_ideas_the_list_does_not_know():
    llm = FakeLLM({
        "translator": {"rows": [_row(explanation="like gene editing with guide RNA"), _row()]},
        "historian": {"later": [{"line": 0, "phrase": "gene editing", "first_known": 2012}]},
    })
    rows = asyncio.run(da.translate("machine learning", [_brief()], 1955, llm))["c"]
    assert [r.analogy_mapping for r in rows] == ["both change"]
    assert "1955" in llm.prompts["historian"]


def test_the_second_look_cannot_remove_ideas_it_dates_inside_the_period():
    llm = FakeLLM({
        "translator": {"rows": [_row()]},
        "historian": {"later": [{"line": 0, "phrase": "synapse", "first_known": 1897}, {"line": 7, "first_known": 2000}, {"line": "x"}, 3]},
    })
    assert asyncio.run(da.translate("machine learning", [_brief()], 1955, llm))["c"]


def test_without_a_cutoff_there_is_no_second_look():
    llm = FakeLLM({"translator": {"rows": [_row()]}})
    asyncio.run(da.translate("machine learning", [_brief()], None, llm))
    assert "historian" not in llm.prompts


def test_our_own_descriptions_do_not_give_away_the_present():
    from app.cross_domain.mechanisms import MECHANISMS

    assert not [e["label"] for e in MECHANISMS.values() if later_ideas(f"{e['label']} {e['description']}", 1955)]


@pytest.mark.parametrize("answer", [None, {}, {"later": "none"}])
def test_an_answer_nobody_could_check_is_not_shown(answer):
    llm = FakeLLM({"translator": {"rows": [_row()]}, "historian": answer})
    assert asyncio.run(da.translate("machine learning", [_brief()], 1955, llm)) == {}


@pytest.mark.parametrize("reply", [[_row()], [{"rows": [_row()]}]])
def test_a_reply_wrapped_in_a_list_is_understood(monkeypatch, reply):
    async def _complete(*args, **kwargs):
        return reply

    monkeypatch.setattr(da, "complete_json", _complete)
    session = da.LLMSession("openai", "k", budget_seconds=30)
    assert asyncio.run(da.translate("machine learning", [_brief()], None, session))["c"]


def test_one_later_remark_does_not_throw_away_the_whole_comparison(monkeypatch):
    from app.cross_domain import critic

    async def _reply(provider, key, prompt):
        if "historian of science" in prompt:
            return {"later": [{"line": 2, "phrase": "gene editing", "first_known": 2012}]}
        row = {"mechanism": "learning", "concept_a": "weight", "concept_b": "synapse", "analogy_mapping": "both change", "where_it_breaks": "timing"}
        return {
            "rosetta_stone": [row],
            "skeptic_verdict": {"critiques": ["Few papers", "Needs gene editing"], "strengths": ["Both adapt"], "required_validations": ["Record a nerve"]},
        }

    monkeypatch.setattr(critic, "complete_json", _reply)
    rows, verdict = asyncio.run(critic._try_llm_enhance(
        "machine learning", "neuroscience", [], [], [], None, llm_provider="openai", llm_api_key="k", max_year=1955,
    ))
    assert len(rows) == 1
    assert (verdict.critiques, verdict.strengths, verdict.required_validations) == (["Few papers"], ["Both adapt"], ["Record a nerve"])


@pytest.mark.parametrize("phrase", ["boolean algebra equations", "Negative feedback", "information theory"])
def test_the_historian_cannot_redate_long_known_ideas(phrase):
    from app.cross_domain.year_limit import lines_after_cutoff

    assert lines_after_cutoff({"later": [{"line": 0, "phrase": phrase, "first_known": 1959}]}, 1955) == set()


@pytest.mark.parametrize("phrase, year", [("quantum information theory", 1955), ("information theory", 1940)])
def test_an_old_name_inside_a_newer_one_protects_nothing(phrase, year):
    from app.cross_domain.year_limit import lines_after_cutoff

    assert lines_after_cutoff({"later": [{"line": 0, "phrase": phrase, "first_known": 1990}]}, year) == {0}
