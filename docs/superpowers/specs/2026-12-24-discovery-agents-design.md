# Discovery agents and rediscovery test

**Status:** built 2026-12-24, including the UI redesign requested the same day.

## Why
A researcher knows one field. They enter one topic, and agents search every other field for ideas
that solve the same underlying problem, then predict what new field could grow from the pairing.
Reference case: "machine learning", using only literature up to 1955, should lead to neuroscience
(neural networks). Before this change, neuroscience was never even searched.

## Approaches considered
- **Better rules only:** free, but cannot reason about a new field.
- **LLM only:** reasons well, but invents evidence and already knows the future.
- **Chosen: LLM agents checked against real papers, with a rule-based fallback for every agent.**

## Agents (`backend/app/cross_domain/discovery_agents.py`)
1. **Problem:** states what the topic is stuck on, as needs tied to a universal function.
2. **Field scouts:** pick fields that already solve those needs. Searches then run in parallel.
3. **Translator:** maps concepts across. Every row must cite a supplied paper.
4. **Predictor:** new field, first experiment, falsifier. It must cite a target-field paper.
5. **Skeptic:** may reject a card or lower its verdict. It can never raise one.

If an agent has no key, times out or returns invalid output, its rule-based version is used, and
`agent_basis` records which version ran. Rule-based output is labelled a suggestion, not a prediction.

## Evidence rules
- Papers must actually be about the target field, or the field is rejected.
- With a cutoff year, papers without a known earlier year are dropped, and Wikipedia and curated
  modern hints are not used.

## Rediscovery test (`backend/app/cross_domain/rediscovery.py`)
Runs known breakthroughs with the literature cut off before they happened. A case passes when an
expected field is in the top 5 **and** is backed by a paper from on or before the cutoff. Results
include the chance of passing by random picks, and flag any wording that did not exist yet.

**Limit:** the field list and LLMs are modern, so a pass shows the evidence existed and the agents
ranked it. It does not prove that they would have made the discovery at the time.

Recorded result on 2026-12-24, rules only: 5 of 6 passed. The miss is simulated annealing (statistical
physics ranked 8th). Results move a little between runs because the paper APIs do. The UI shows this
recording from `frontend/src/data/recordedTest.json`, with a button to run each case live.

## Paper sources
OpenAlex has a free daily budget. When it does not answer, Crossref fills in, counts of joint work are
shown as unknown, and the result carries a warning. `OPENALEX_API_KEY` is optional and raises the budget.

## Interface
- **Palette:** neutral black, greys and white. Ember, a muted red running into orange, is the only hue and
  appears only on edges, glows and small marks. Tokens are in `frontend/src/index.css`.
- **Idea:** an eclipse. The researcher's topic is the pale disc, the other field the dark disc, and the new
  field appears in the overlap. Pale and dark carry the same meaning on every page.
- **Reasoning:** the five agents are the navigation of a run. Each opens what it looked at, noticed, decided
  and ruled out, with the reason and the papers. The server sends these as `thoughts` on every step event,
  built in `backend/app/cross_domain/reasoning.py` only from what the agent used. Each step also says whether
  it followed rules or used an LLM. Field searches report one by one as they finish.
- **Navigation:** no sidebar and no floating bar. Main pages are plain words in a top bar, with the rest under
  "More" (one "Menu" on small screens).
- **Look:** a research ledger. Type, hairlines and one small corner radius carry it; the eclipse is the only round,
  glowing thing. No pills, card grids, icon discs or moving borders.
- **Motion:** only where it says something: the eclipse closing, a step being worked on, and the fields orbiting a
  topic on the landing page. Reduced motion is respected. The few animated parts come from Magic UI.
- **Honesty:** rule-based output is called "a direction to try", never a prediction. Unknown counts say so.
