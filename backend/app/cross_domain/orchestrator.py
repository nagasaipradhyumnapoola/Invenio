"""Orchestrator for running the full 6-agent cross-domain discovery pipeline."""

import logging
from typing import Optional

from app.cross_domain.agents import (
    AnalogyCorrelationAgent,
    DomainScoutAgent,
    EvidenceNoveltyAgent,
    HypothesisSynthesisAgent,
    MultiDomainResearchAgent,
    find_shared_citations,
)
from app.cross_domain.critic import SkepticCriticAgent
from app.cross_domain.mechanisms import parse_domain_query
from app.cross_domain.models import CrossDomainDiscoveryResult

logger = logging.getLogger(__name__)


class CrossDomainOrchestrator:
    def __init__(self):
        self.scout = DomainScoutAgent()
        self.researcher = MultiDomainResearchAgent()
        self.correlator = AnalogyCorrelationAgent()
        self.evidencer = EvidenceNoveltyAgent()
        self.synthesizer = HypothesisSynthesisAgent()
        self.critic = SkepticCriticAgent()

    async def discover(
        self,
        query: str,
        domain_b: Optional[str] = None,
        auto_discover: bool = True,
        limit_per_domain: int = 16,
        max_year: Optional[int] = None,
        llm_provider: Optional[str] = None,
        llm_api_key: Optional[str] = None,
    ) -> CrossDomainDiscoveryResult:
        domain_a, parsed_b = parse_domain_query(query, domain_b)
        mode = "pair" if parsed_b else "auto"

        # 1. Fetch Domain A corpus (respecting optional Time-Travel max_year)
        papers_a = await self.researcher.fetch_corpus(domain_a, limit=limit_per_domain, max_year=max_year)

        # 2. Domain Scout: atlas candidates + open-world Swanson ABC pivots
        _, candidates, swanson_bridges = await self.scout.discover_candidates(
            domain_a, papers_a, top_k=5, max_year=max_year, skip_counts=bool(parsed_b)
        )
        if parsed_b:
            chosen_b = parsed_b
        elif auto_discover and candidates:
            chosen_b = candidates[0].domain
        elif swanson_bridges:
            chosen_b = swanson_bridges[0].target_field
        else:
            chosen_b = "statistical physics"

        # 3. Fetch Corpus B, intersection A∩B, OpenAlex hit counts, AND publication-year trend
        papers_a, papers_b, inter_papers, count_a, count_b, count_inter, trend = await self.researcher.fetch_pair(
            domain_a=domain_a,
            domain_b=chosen_b,
            limit_per_domain=limit_per_domain,
            pre_fetched_a=papers_a,
            max_year=max_year,
        )

        # 4. Bibliographic coupling (shared foundational citations across BOTH fields!)
        shared_citations = await find_shared_citations(papers_a, papers_b, max_results=8)

        # 5. Pure-Python structural analogy, domain distance, named clusters & bipartite KG
        corr = self.correlator.analyze(
            domain_a=domain_a,
            domain_b=chosen_b,
            papers_a=papers_a,
            papers_b=papers_b,
            count_a=count_a,
            count_b=count_b,
            count_inter=count_inter,
            shared_citations_count=len(shared_citations),
        )

        # 6. Real claim extraction, limitation->method transfer, polarity contradictions
        claims, lim_method_pairs, contradictions = self.evidencer.analyze(
            domain_a=domain_a,
            domain_b=chosen_b,
            papers_a=papers_a,
            papers_b=papers_b,
            mechanism_matches=corr["mechanism_matches"],
        )

        # 7. Falsifiable opportunity & hypothesis synthesis
        opportunities = self.synthesizer.synthesize(
            domain_a=domain_a,
            domain_b=chosen_b,
            domain_distance=corr["domain_distance"],
            analogy_score=corr["analogy_score"],
            white_space_novelty=corr["white_space_novelty"],
            opportunity_score=corr["opportunity_score"],
            maturity_stage=corr["maturity_stage"],
            intersection_count=count_inter,
            mechanism_matches=corr["mechanism_matches"],
            bridges=corr["bridges"],
            lim_method_pairs=lim_method_pairs,
            intersection_papers=inter_papers,
        )

        # 8. Rosetta Stone mapping & Skeptic / Critic Agent (optional LLM upgrade)
        rosetta_stone, skeptic_verdict, llm_enhanced = await self.critic.evaluate(
            domain_a=domain_a,
            domain_b=chosen_b,
            domain_distance=corr["domain_distance"],
            analogy_score=corr["analogy_score"],
            intersection_count=count_inter,
            maturity_stage=corr["maturity_stage"],
            mechanism_matches=corr["mechanism_matches"],
            bridges=corr["bridges"],
            shared_citations=shared_citations,
            lim_method_pairs=lim_method_pairs,
            papers_a=papers_a,
            papers_b=papers_b,
            llm_provider=llm_provider,
            llm_api_key=llm_api_key,
            max_year=max_year,
        )

        summary_metrics = {
            "mode": mode,
            "domain_a": domain_a,
            "domain_b": chosen_b,
            "max_year": max_year,
            "papers_a": len(papers_a),
            "papers_b": len(papers_b),
            "total_papers": len(papers_a) + len(papers_b) + len(inter_papers),
            "intersection_papers": len(inter_papers),
            "existing_intersection_count": count_inter,
            "shared_citations_count": len(shared_citations),
            "swanson_bridges_count": len(swanson_bridges),
            "domain_distance": corr["domain_distance"],
            "analogy_score": corr["analogy_score"],
            "white_space_novelty": corr["white_space_novelty"],
            "opportunity_score": corr["opportunity_score"],
            "maturity_stage": corr["maturity_stage"],
            "skeptic_verdict": skeptic_verdict.verdict,
            "skeptic_rigor": skeptic_verdict.rigor_score,
            "llm_enhanced": llm_enhanced,
            "shared_mechanisms_count": len(corr["mechanism_matches"]),
            "bridges_found": len(corr["bridges"]),
            "gaps_found": len(corr["gaps"]),
            "opportunities_found": len(opportunities),
            "claims_extracted": len(claims),
            "contradictions_found": len(contradictions),
            "limitation_method_pairs": len(lim_method_pairs),
            "ready_for_report": True,
        }

        return CrossDomainDiscoveryResult(
            query=query,
            mode=mode,
            domain_a=domain_a,
            domain_b=chosen_b,
            max_year=max_year,
            candidate_domains=candidates,
            swanson_bridges=swanson_bridges,
            papers_a=papers_a,
            papers_b=papers_b,
            intersection_papers=inter_papers,
            intersection_count=count_inter,
            intersection_trend=trend,
            shared_citations=shared_citations,
            domain_a_signature=corr["domain_a_signature"],
            domain_b_signature=corr["domain_b_signature"],
            domain_distance=corr["domain_distance"],
            analogy_score=corr["analogy_score"],
            white_space_novelty=corr["white_space_novelty"],
            opportunity_score=corr["opportunity_score"],
            maturity_stage=corr["maturity_stage"],
            mechanism_matches=corr["mechanism_matches"],
            rosetta_stone=rosetta_stone,
            skeptic_verdict=skeptic_verdict,
            bridges=corr["bridges"],
            limitation_method_pairs=lim_method_pairs,
            clusters=corr["clusters"],
            claims=claims,
            contradictions=contradictions,
            gaps=corr["gaps"],
            opportunities=opportunities,
            graph_nodes=corr["graph_nodes"],
            graph_edges=corr["graph_edges"],
            llm_enhanced=llm_enhanced,
            summary_metrics=summary_metrics,
        )
