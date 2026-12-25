# Invenio — REST API Reference

## Overview

All API endpoints are prefixed with /api/v1/. The API follows REST conventions and returns JSON.

**Base URL (development):** http://localhost:8000/api/v1

**Interactive Docs:** http://localhost:8000/api/docs (Swagger UI)

**OpenAPI Schema:** http://localhost:8000/api/openapi.json

## Discovery: the five agents

### `POST /api/v1/correlation/explore/stream`
Runs the five agents and streams their progress as server-sent events: `step` for each stage, with the agent's reasoning, then one `result`, or one `error`. `POST /api/v1/correlation/explore` returns only the result.

```json
{
  "topic": "machine learning",
  "max_year": 1955,
  "llm_provider": "none"
}
```

- `max_year` (optional): hide everything published later.
- `llm_provider`: `none`, `gemini` or `openai`. With the last two, send the visitor's key as `llm_api_key`.
- In the result, `null` counts mean the source did not answer. `source_warnings` says which part was limited and why.

### `GET /api/v1/correlation/rediscovery/cases` and `POST /api/v1/correlation/rediscovery`
The time test: lists the historical cases, and runs one of them by `case_id`.

## Correlation Engine

### `GET /api/v1/correlation/graph`
Discovers hidden relationships, gaps, and opportunities from a research query.

**Query Parameters:**
- `query` (string, required): The research topic.
- `limit` (int, optional): Papers to pull into engine. Default `30`.

**Response (`200 OK`):**
```json
{
  "nodes": [
    {
      "id": "openalex:W123",
      "label": "Attention Is All You Need",
      "group": "paper",
      "properties": { "year": 2017, "citations": 120000 }
    }
  ],
  "edges": [
    {
      "id": "edge_w123_w456",
      "source": "openalex:W123",
      "target": "openalex:W456",
      "relationship": "related_to",
      "weight": 0.85,
      "evidence": [
        {
          "id": "ev_1",
          "description": "High topic overlap (85%): transformers, self-attention",
          "confidence": 0.9,
          "supporting_paper_ids": ["openalex:W123", "openalex:W456"]
        }
      ]
    }
  ],
  "gaps": [
    {
      "id": "gap_structural_0",
      "title": "Disconnected Research Domains",
      "description": "Cluster A is entirely disconnected from Cluster B.",
      "reason": "Lack of cross-citations between these fields.",
      "confidence": 0.85,
      "relevant_node_ids": ["openalex:W123", "arxiv:2104.0001"]
    }
  ],
  "opportunities": [
    {
      "id": "opp_bridge_0",
      "title": "Bridge: Vision Models and NLP",
      "summary": "Opportunity to apply methods from one cluster to the other.",
      "reasoning": "Cluster A is entirely disconnected from Cluster B.",
      "connected_domains": ["computer vision", "transformers"],
      "supporting_paper_ids": ["openalex:W123"],
      "potential_applications": ["Cross-domain methodology transfer"],
      "confidence": 0.85,
      "evidence": [...]
    }
  ]
}
```

## Workflow Engine

### `POST /api/v1/workflow/run`
Starts an asynchronous research pipeline.

**Request Body:**
```json
{
  "query": "quantum error correction"
}
```

**Response (`200 OK`):**
```json
{
  "run_id": "uuid"
}
```

### `GET /api/v1/workflow/status/{run_id}`
Retrieves real-time node statuses and execution logs.

**Response (`200 OK`):**
```json
{
  "run": {
    "id": "uuid",
    "query": "quantum error correction",
    "status": "running",
    "start_time": "2026-07-31T...",
    "end_time": null,
    "nodes": [
      {
        "id": "node_search",
        "type": "research_search",
        "label": "Research Search",
        "status": "completed",
        "execution_ms": 1050,
        "confidence": 0.95
      }
    ],
    "logs": [
      {
        "id": "log_uuid",
        "timestamp": "2026-07-31T...",
        "level": "success",
        "message": "Discovered 30 papers...",
        "node_id": "node_search"
      }
    ]
  }
}
```

## Workspace Engine

### `POST /api/v1/workspace/generate`
Generates a structured workspace from a completed workflow run.

**Request Body:**
```json
{
  "run_id": "uuid"
}
```

**Response (`200 OK`):**
```json
{
  "workspace_id": "uuid"
}
```

### `GET /api/v1/workspace/{workspace_id}`
Retrieves a generated workspace with all report sections.

**Response (`200 OK`):**
```json
{
  "workspace": {
    "id": "uuid",
    "run_id": "uuid",
    "query": "quantum error correction",
    "sections": [
      {
        "id": "uuid",
        "title": "Executive Summary",
        "content": "This report synthesizes...",
        "type": "summary",
        "insights": []
      }
    ]
  }
}
```

### `POST /api/v1/workspace/export`
Exports a workspace to a specified format.

**Request Body:**
```json
{
  "workspace_id": "uuid",
  "format": "markdown" // or "html", "bibtex"
}
```

**Response (`200 OK`):**
```json
{
  "content": "# Research Report...\n\n..."
}
```

---

## Datasets, repositories and papers

| Method | Path | Description |
|---|---|---|
| GET | /research/search | Search papers in several sources |
| GET | /research/datasets | Search datasets |
| GET | /research/repositories | Search code repositories |

## Authentication and limits

There is no login. Each visitor may start a limited number of discoveries and searches per minute; above that the API answers `429` with a `Retry-After` header. Errors have the form `{"detail": "message"}`.
