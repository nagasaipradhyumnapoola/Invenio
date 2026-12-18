"""Pydantic models for cross-domain multi-agent research discovery."""

from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field

from app.correlation.models import GraphEdge, GraphNode, ResearchGap
from app.research.models import Paper


class DomainSignature(BaseModel):
    domain: str
    paper_count: int = 0
    total_available_count: int = 0
    top_concepts: List[str] = Field(default_factory=list)
    top_keywords: List[str] = Field(default_factory=list)
    top_fields: List[str] = Field(default_factory=list)
    mechanism_scores: Dict[str, float] = Field(default_factory=dict)
    top_mechanisms: List[str] = Field(default_factory=list)


class MechanismMatch(BaseModel):
    mechanism_id: str
    label: str
    description: str
    domain_a_score: float
    domain_b_score: float
    bridge_strength: float
    matched_terms_a: List[str] = Field(default_factory=list)
    matched_terms_b: List[str] = Field(default_factory=list)
    paper_a_ids: List[str] = Field(default_factory=list)
    paper_b_ids: List[str] = Field(default_factory=list)


class CrossDomainBridge(BaseModel):
    id: str
    source_paper_id: str
    source_title: str
    target_paper_id: str
    target_title: str
    shared_mechanisms: List[str] = Field(default_factory=list)
    mechanism_score: float
    semantic_score: float
    combined_score: float
    explanation: str
    excerpt_a: str = ""
    excerpt_b: str = ""


class LimitationMethodPair(BaseModel):
    id: str
    source_domain: str
    target_domain: str
    limitation_text: str
    limitation_paper_id: str
    limitation_paper_title: str
    method_text: str
    method_paper_id: str
    method_paper_title: str
    shared_mechanism: str
    score: float
    rationale: str


class ExtractedClaim(BaseModel):
    id: str
    type: Literal["contribution", "limitation", "method", "result", "future_work"]
    text: str
    confidence: float
    source_paper_id: str
    source_title: str = ""
    domain: str = ""
    mechanisms: List[str] = Field(default_factory=list)


class RealContradiction(BaseModel):
    id: str
    description: str
    confidence: float
    shared_terms: List[str] = Field(default_factory=list)
    evidence: Dict[str, Any] = Field(default_factory=dict)


class CrossDomainOpportunity(BaseModel):
    id: str
    title: str
    domain_a: str
    domain_b: str
    summary: str
    reasoning: str
    shared_mechanisms: List[str] = Field(default_factory=list)
    domain_distance: float
    analogy_score: float
    white_space_novelty: float
    opportunity_score: float
    existing_intersection_count: int
    maturity_stage: Literal["white-space", "emerging", "active", "saturated"]
    research_question: str
    hypothesis: str
    experimental_protocol: str
    potential_applications: List[str] = Field(default_factory=list)
    supporting_papers_a: List[str] = Field(default_factory=list)
    supporting_papers_b: List[str] = Field(default_factory=list)
    intersection_papers: List[str] = Field(default_factory=list)
    confidence: float


class CandidateDomainScore(BaseModel):
    domain: str
    discipline_group: str
    distance_estimate: float
    shared_mechanisms: List[str] = Field(default_factory=list)
    analogy_preview: float
    existing_intersection_count: Optional[int] = None
    discovery_score: float


class NamedCluster(BaseModel):
    id: str
    name: str
    domain: str
    top_terms: List[str] = Field(default_factory=list)
    paper_ids: List[str] = Field(default_factory=list)


class CrossDomainDiscoveryResult(BaseModel):
    query: str
    mode: Literal["pair", "auto"]
    domain_a: str
    domain_b: str
    candidate_domains: List[CandidateDomainScore] = Field(default_factory=list)
    papers_a: List[Paper] = Field(default_factory=list)
    papers_b: List[Paper] = Field(default_factory=list)
    intersection_papers: List[Paper] = Field(default_factory=list)
    intersection_count: int = 0
    domain_a_signature: DomainSignature
    domain_b_signature: DomainSignature
    domain_distance: float
    analogy_score: float
    white_space_novelty: float
    opportunity_score: float
    maturity_stage: Literal["white-space", "emerging", "active", "saturated"]
    mechanism_matches: List[MechanismMatch] = Field(default_factory=list)
    bridges: List[CrossDomainBridge] = Field(default_factory=list)
    limitation_method_pairs: List[LimitationMethodPair] = Field(default_factory=list)
    clusters: List[NamedCluster] = Field(default_factory=list)
    claims: List[ExtractedClaim] = Field(default_factory=list)
    contradictions: List[RealContradiction] = Field(default_factory=list)
    gaps: List[ResearchGap] = Field(default_factory=list)
    opportunities: List[CrossDomainOpportunity] = Field(default_factory=list)
    graph_nodes: List[GraphNode] = Field(default_factory=list)
    graph_edges: List[GraphEdge] = Field(default_factory=list)
    summary_metrics: Dict[str, Any] = Field(default_factory=dict)
