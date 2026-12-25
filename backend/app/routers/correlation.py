from fastapi import APIRouter, Depends, Query, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from typing import List, Optional
import json
import logging

from app.core.rate_limit import limit_discovery
from app.schemas.correlation import CorrelationRequest
from app.correlation.models import CorrelationResponse
from app.correlation.service import CorrelationService
from app.cross_domain.models import CrossDomainDiscoveryResult
from app.cross_domain.orchestrator import CrossDomainOrchestrator
from app.cross_domain.radar import InterdisciplinaryRadar, TopicRadarResult
from app.cross_domain.rediscovery import CASES, RediscoveryCase, RediscoveryResult, get_case, run_case
from app.services.research import ResearchService

router = APIRouter()
logger = logging.getLogger(__name__)


class ExploreTopicRequest(BaseModel):
    topic: str = Field(..., min_length=2, description="A single research topic, e.g. 'vector embeddings'")
    max_results: int = Field(0, ge=0, le=25, description="0 = unlimited (return all strong verified possibilities found)")
    max_year: Optional[int] = Field(None, ge=1900, le=2030, description="Optional Time-Travel cutoff year")
    llm_provider: Optional[str] = Field(None, description="Optional: 'gemini' or 'openai'")
    llm_api_key: Optional[str] = Field(None, description="Optional user-supplied LLM API key")


@router.post("/explore", response_model=TopicRadarResult, dependencies=[Depends(limit_discovery)])
async def explore_topic(request: ExploreTopicRequest) -> TopicRadarResult:
    """
    Single-topic Interdisciplinary Discovery Radar:
    Enter ONE topic (e.g., 'vector embeddings') and automatically discover
    multiple diverse distant fields it correlates with, how each bridge works,
    what NEW interdisciplinary topic it could lead to, and an honest Skeptic verdict.
    """
    try:
        radar = InterdisciplinaryRadar()
        return await radar.explore(
            topic=request.topic,
            max_results=request.max_results,
            max_year=request.max_year,
            llm_provider=request.llm_provider,
            llm_api_key=request.llm_api_key,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/explore/stream", dependencies=[Depends(limit_discovery)])
async def explore_topic_stream(request: ExploreTopicRequest):
    """
    Live SSE stream yielding AGY-style vertical agent chain steps in real time,
    followed by the final verified TopicRadarResult.
    """
    async def event_gen():
        radar = InterdisciplinaryRadar()
        try:
            async for evt_type, payload in radar.explore_stream(
                topic=request.topic,
                max_results=request.max_results,
                max_year=request.max_year,
                llm_provider=request.llm_provider,
                llm_api_key=request.llm_api_key,
            ):
                yield f"event: {evt_type}\ndata: {payload.model_dump_json()}\n\n"
        except ValueError as e:
            yield f"event: error\ndata: {json.dumps({'detail': str(e)})}\n\n"
        except Exception:
            logger.exception("A discovery run failed")
            yield f"event: error\ndata: {json.dumps({'detail': 'The search failed on our side. Please try again.'})}\n\n"

    return StreamingResponse(
        event_gen(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


class RediscoveryRequest(BaseModel):
    case_id: str
    llm_provider: Optional[str] = None
    llm_api_key: Optional[str] = None


@router.get("/rediscovery/cases", response_model=List[RediscoveryCase])
async def list_rediscovery_cases() -> List[RediscoveryCase]:
    return CASES


@router.post("/rediscovery", response_model=RediscoveryResult, dependencies=[Depends(limit_discovery)])
async def run_rediscovery(request: RediscoveryRequest) -> RediscoveryResult:
    """Hide everything after the case's cutoff year and see if the agents still find the right field."""
    case = get_case(request.case_id)
    if case is None:
        raise HTTPException(status_code=404, detail=f"Unknown rediscovery case: {request.case_id}")
    return await run_case(case, request.llm_provider, request.llm_api_key)


class CrossDomainRequest(BaseModel):
    query: str = Field(..., min_length=2, description="Domain A or combined query like 'neurology + machine learning'")
    domain_b: Optional[str] = Field(None, description="Optional distant Domain B to correlate with")
    auto_discover: bool = Field(True, description="When domain_b is omitted, auto-discover the best distant domain")
    limit_per_domain: int = Field(16, ge=4, le=30)
    max_year: Optional[int] = Field(None, ge=1950, le=2030, description="Optional Time-Travel backtest cutoff year")
    llm_provider: Optional[str] = Field(None, description="Optional LLM provider: 'gemini' or 'openai'")
    llm_api_key: Optional[str] = Field(None, description="Optional user-supplied API key for Rosetta Stone & Skeptic enhancement")


def get_correlation_service() -> CorrelationService:
    return CorrelationService()


def get_research_service() -> ResearchService:
    return ResearchService()


@router.post("/cross-domain", response_model=CrossDomainDiscoveryResult, dependencies=[Depends(limit_discovery)])
async def discover_cross_domain(request: CrossDomainRequest) -> CrossDomainDiscoveryResult:
    """
    Runs the full 6-agent cross-domain discovery pipeline:
    Domain Scout (Atlas + Swanson ABC) -> Multi-Domain Research (A, B, A∩B + Trend)
    -> Bibliographic Coupling -> Structural Analogy -> Evidence & Limitation-Method Matching
    -> Hypothesis Synthesis -> Rosetta Stone & Skeptic Critic (optional LLM upgrade).
    """
    try:
        orchestrator = CrossDomainOrchestrator()
        return await orchestrator.discover(
            query=request.query,
            domain_b=request.domain_b,
            auto_discover=request.auto_discover,
            limit_per_domain=request.limit_per_domain,
            max_year=request.max_year,
            llm_provider=request.llm_provider,
            llm_api_key=request.llm_api_key,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/graph", response_model=CorrelationResponse, dependencies=[Depends(limit_discovery)])
async def get_correlation_graph(
    query: str = Query(..., description="The research query to analyze"),
    limit: int = Query(30, ge=5, le=100),
    res_service: ResearchService = Depends(get_research_service),
    corr_service: CorrelationService = Depends(get_correlation_service)
) -> CorrelationResponse:
    """
    Executes a search, then pipes the results through the Correlation Intelligence Engine.
    Returns the Knowledge Graph, Gaps, and Opportunities.
    """
    try:
        # 1. Fetch normalized, deduplicated, ranked papers
        search_res = await res_service.search_papers(query=query, limit=limit)
        papers = search_res.papers
        
        if not papers:
            return CorrelationResponse(nodes=[], edges=[], gaps=[], opportunities=[])
            
        # 2. Run correlation engine
        return corr_service.process_papers(papers)
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
