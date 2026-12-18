from fastapi import APIRouter, Depends, Query, HTTPException
from pydantic import BaseModel, Field
from typing import Optional

from app.schemas.correlation import CorrelationRequest
from app.correlation.models import CorrelationResponse
from app.correlation.service import CorrelationService
from app.cross_domain.models import CrossDomainDiscoveryResult
from app.cross_domain.orchestrator import CrossDomainOrchestrator
from app.services.research import ResearchService

router = APIRouter()


class CrossDomainRequest(BaseModel):
    query: str = Field(..., min_length=2, description="Domain A or combined query like 'neurology + machine learning'")
    domain_b: Optional[str] = Field(None, description="Optional distant Domain B to correlate with")
    auto_discover: bool = Field(True, description="When domain_b is omitted, auto-discover the best distant domain")
    limit_per_domain: int = Field(16, ge=4, le=30)


def get_correlation_service() -> CorrelationService:
    return CorrelationService()


def get_research_service() -> ResearchService:
    return ResearchService()


@router.post("/cross-domain", response_model=CrossDomainDiscoveryResult)
async def discover_cross_domain(request: CrossDomainRequest) -> CrossDomainDiscoveryResult:
    """
    Runs the full multi-agent cross-domain discovery pipeline:
    Domain Scout -> Multi-Domain Research (A, B, A∩B) -> Analogy & Mechanism Correlation
    -> Evidence & Limitation-Method Matching -> Hypothesis Synthesis.
    """
    try:
        orchestrator = CrossDomainOrchestrator()
        return await orchestrator.discover(
            query=request.query,
            domain_b=request.domain_b,
            auto_discover=request.auto_discover,
            limit_per_domain=request.limit_per_domain,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/graph", response_model=CorrelationResponse)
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
