# Invenio

## The Problem

Scientific knowledge is scattered across papers, datasets, patents and code repositories. Finding meaningful connections between these sources often requires hours of manual research, and promising research directions can be overlooked.

## What We Are Building

Invenio is an AI research workspace that helps researchers connect information across scientific sources, explore related discoveries and identify possible research opportunities that conventional search may miss.

**Status:** Working prototype. Five agents search other fields and suggest new ones; user accounts and databases are not built yet.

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
