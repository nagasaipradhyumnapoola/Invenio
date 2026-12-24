"""
Research Router — /api/v1/research

Handles all scientific literature discovery and retrieval endpoints.

Phase 1: Module stub. No endpoints implemented.

Phase 2 Endpoints:
  GET  /api/v1/research/papers          — Paginated paper list with filters
  GET  /api/v1/research/papers/{id}     — Paper detail with related entities
  GET  /api/v1/research/search          — Semantic search across paper corpus
  POST /api/v1/research/papers/import   — Import paper from DOI or ArXiv ID

Dependencies (Phase 2):
  - ResearchService (app.services.research)
  - OpenAlex API client (app.core.external.openalex)
  - Semantic Scholar API client (app.core.external.semantic_scholar)
  - Redis cache (app.core.cache)

Authentication: Required (Phase 3)
Rate Limiting: 100 requests/minute (Phase 2)
"""

from fastapi import APIRouter, Depends, Query
from typing import Optional
import logging

from app.schemas.research import SearchResponse
from app.services.research import ResearchService
from app.core.config import settings
from app.core.http_client import get_http_client
from app.core.rate_limit import limit_search
from app.cross_domain.text_math import TTLCache

router = APIRouter()
logger = logging.getLogger(__name__)
_EXTERNAL_CACHE = TTLCache(ttl_seconds=900, max_size=128)


def get_research_service() -> ResearchService:
    return ResearchService()


@router.get("/search", response_model=SearchResponse, dependencies=[Depends(limit_search)])
async def search_papers(
    query: str = Query(..., description="Search query string"),
    limit: int = Query(settings.PROVIDER_MAX_RESULTS, ge=1, le=100),
    source: Optional[str] = Query(None, description="Filter by specific source (e.g., 'openalex', 'arxiv')"),
    service: ResearchService = Depends(get_research_service)
) -> SearchResponse:
    """
    Semantic search across multiple scientific paper sources.
    Fetches, normalizes, deduplicates, and ranks results.
    """
    return await service.search_papers(query=query, limit=limit, source_filter=source)


@router.get("/datasets", dependencies=[Depends(limit_search)])
async def search_datasets(
    query: str = Query(..., min_length=2),
    limit: int = Query(12, ge=1, le=30),
) -> dict:
    """Fetch real public research datasets from the Hugging Face Hub API."""
    key = f"hf:{query.lower().strip()}:{limit}"
    cached = _EXTERNAL_CACHE.get(key)
    if cached is not None:
        return cached

    client = get_http_client()
    try:
        resp = await client.get(
            "https://huggingface.co/api/datasets",
            params={"search": query, "limit": limit, "sort": "downloads", "direction": -1},
        )
        resp.raise_for_status()
        items = resp.json() if isinstance(resp.json(), list) else []
        datasets = [
            {
                "id": item.get("id", ""),
                "name": item.get("id", ""),
                "description": (item.get("description") or "").strip()[:320] or f"Public Hugging Face dataset matching '{query}'.",
                "downloads": int(item.get("downloads") or 0),
                "likes": int(item.get("likes") or 0),
                "tags": (item.get("tags") or [])[:6],
                "url": f"https://huggingface.co/datasets/{item.get('id', '')}",
                "last_modified": item.get("lastModified"),
                "source": "huggingface",
            }
            for item in items
            if item.get("id")
        ]
        result = {"query": query, "datasets": datasets, "total": len(datasets)}
        _EXTERNAL_CACHE.set(key, result)
        return result
    except Exception as e:
        logger.warning(f"HuggingFace dataset lookup failed for '{query}': {e}")
        return {"query": query, "datasets": [], "total": 0, "error": str(e)}


@router.get("/repositories", dependencies=[Depends(limit_search)])
async def search_repositories(
    query: str = Query(..., min_length=2),
    limit: int = Query(12, ge=1, le=30),
) -> dict:
    """Fetch real open-source research repositories from GitHub Search API."""
    key = f"gh:{query.lower().strip()}:{limit}"
    cached = _EXTERNAL_CACHE.get(key)
    if cached is not None:
        return cached

    client = get_http_client()
    try:
        resp = await client.get(
            "https://api.github.com/search/repositories",
            params={"q": query, "sort": "stars", "order": "desc", "per_page": limit},
            headers={"Accept": "application/vnd.github+json"},
        )
        resp.raise_for_status()
        items = resp.json().get("items") or []
        repos = [
            {
                "id": str(item.get("id", "")),
                "name": item.get("full_name", ""),
                "description": (item.get("description") or "").strip() or "No description provided.",
                "language": item.get("language") or "Unknown",
                "stars": int(item.get("stargazers_count") or 0),
                "forks": int(item.get("forks_count") or 0),
                "topics": (item.get("topics") or [])[:6],
                "url": item.get("html_url", ""),
                "updated_at": item.get("updated_at"),
                "source": "github",
            }
            for item in items
            if item.get("full_name")
        ]
        result = {"query": query, "repositories": repos, "total": len(repos)}
        _EXTERNAL_CACHE.set(key, result)
        return result
    except Exception as e:
        logger.warning(f"GitHub repository lookup failed for '{query}': {e}")
        return {"query": query, "repositories": [], "total": 0, "error": str(e)}
