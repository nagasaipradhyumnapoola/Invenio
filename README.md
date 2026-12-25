# Invenio

Give Invenio one research topic. Five agents search other fields for the same problem, already solved there, and suggest what new field could grow from it.

The idea comes from history: neural networks started when people working on learning machines looked at neuroscience. Invenio looks for the next connection like that, and shows the papers and the reasoning behind each suggestion.

## The five agents

| Agent | What it does |
|---|---|
| Problem | Finds what your topic is stuck on |
| Scouts | Search up to 16 other fields for papers on the same problem |
| Translator | Maps the other field's concepts onto yours, and says where the comparison breaks |
| Predictor | Proposes the new field, a first experiment, and a result that would prove it wrong |
| Skeptic | Throws out what the papers cannot carry |

The page shows each agent's reasoning while it works. Papers come from OpenAlex, Crossref, arXiv, Europe PMC and Wikipedia. When a source does not answer, the page says so; missing numbers are shown as unknown, never guessed.

**Without an AI key** the agents follow fixed rules and make suggestions. **With a key** (Google Gemini or OpenAI, added in Settings) they write their own predictions.

## The time test

Pick a year and Invenio hides everything published later. If it still finds the field behind a real breakthrough, the evidence was there. The recorded score, without AI, is 5 of 6: it misses simulated annealing. The cases were picked by us, so read the score with care; the Time test page explains why.

## Run it on your computer

You need Node.js 20 or newer and Python 3.11 or newer.

```bash
# Windows
.\scripts\setup.ps1

# Linux or Mac
bash scripts/setup.sh
```

Then start both parts, each in its own terminal:

```bash
cd backend
.venv\Scripts\activate          # Linux or Mac: source .venv/bin/activate
uvicorn app.main:app --reload   # http://localhost:8000, API pages at /api/docs
```

```bash
cd frontend
npm run dev                     # http://localhost:3000
```

Settings live in `.env` in the project folder; `.env.example` explains each one. Everything works with the defaults. The most useful one to add is a free `OPENALEX_API_KEY`: without it OpenAlex allows only a small number of searches a day, about a few runs.

## Put it online

`vercel.json` deploys both parts to Vercel as one project (leave Root Directory blank). Two things to know:

- Connect an Upstash Redis store, so saved runs are shared between server instances. It provides `KV_REST_API_URL` and `KV_REST_API_TOKEN`.
- **The API has no login.** Visitors use their own AI key. If you set `ALLOW_SERVER_LLM_KEYS=true`, any visitor can spend yours.

A run takes under a minute without AI and up to about two minutes with it, depending on the model.

## Check your changes

```bash
cd backend && pip install pytest && python -m pytest tests
cd backend && python scripts/rediscovery.py   # the time test, uses the live paper sources
cd frontend && npm run typecheck && npm run build
```

## Where things are

| Folder | Holds |
|---|---|
| `backend/app/cross_domain/` | The five agents, the paper search, the year limit and the time test |
| `backend/app/routers/` | The API addresses |
| `backend/tests/` | Backend tests |
| `frontend/src/` | The website |
| `docs/` | [API](./docs/API.md), [coding standards](./docs/CODING_STANDARDS.md), and the original long-term plan |

The first plan for this project also included user accounts, PostgreSQL and Neo4j. Those are not built. `nitro/`, `shared/`, `backend/src/` and a few files in `backend/app/` are empty outlines from that plan.
