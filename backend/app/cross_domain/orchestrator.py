"""Orchestrator for running the full 5-agent cross-domain discovery pipeline."""

import logging
from typing import Optional

from app.cross_domain.agents import (
    AnalogyCorrelationAgent,
    DomainScoutAgent,
    EvidenceNoveltyAgent,
    HypothesisSynthesisAgent,
    MultiDomainResearchAgent,
)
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

    async def discover(
        self,
        query: str,
        domain_b: Optional[str] = None,
        auto_discover: bool = True,
        limit_per_domain: int = 16,
    ) -> CrossDomainDiscoveryResult:
        domain_a, parsed_b = parse_domain_query(query, domain_b)
        mode = "pair" if parsed_b else "auto"

        # Step 1: Fetch Domain A corpus
        papers_a = await self.researcher.fetch_corpus(domain_a, limit=limit_per_domain)

        # Step 2: Determine Domain B (explicit pair or DomainScout auto-discovery)
        candidates = []
        if parsed_b:
            chosen_b = parsed_b
            _, candidates = await self.scout.discover_candidates(domain_a, papers_a, top_k=5)
        elif auto_discover:
            _, candidates = await self.scout.discover_candidates(domain_a, papers_a, top_k=5)
            chosen_b = candidates[0].domain if candidates else "statistical physics"
        else:
            chosen_b = "statistical physics"

        # Step 3: Fetch Corpus B and existing intersection A∩B + OpenAlex hit counts
        papers_a, papers_b, inter_papers, count_a, count_b, count_inter = await self.researcher.fetch_pair(
            domain_a=domain_a,
            domain_b=chosen_b,
            limit_per_domain=limit_per_domain,
            pre_fetched_a=papers_a,
        )

        # Step 4: Structural analogy, domain distance, named clusters & bipartite KG
        corr = self.correlator.analyze(
            domain_a=domain_a,
            domain_b=chosen_b,
            papers_a=papers_a,
            papers_b=papers_b,
            count_a=count_a,
            count_b=count_b,
            count_inter=count_inter,
        )

        # Step 5: Real claim extraction, limitation->method transfer, contradictions
        claims, lim_method_pairs, contradictions = self.evidencer.analyze(
            domain_a=domain_a,
            domain_b=chosen_b,
            papers_a=papers_a,
            papers_b=papers_b,
            mechanism_matches=corr["mechanism_matches"],
        )

        # Step 6: Falsifiable cross-domain opportunity & hypothesis synthesis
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

        summary_metrics = {
            "mode": mode,
            "domain_a": domain_a,
            "domain_b": chosen_b,
            "papers_a": len(papers_a),
            "papers_b": len(papers_b),
            "total_papers": len(papers_a) + len(papers_b) + len(inter_papers),
            "intersection_papers": len(inter_papers),
            "existing_intersection_count": count_inter,
            "domain_distance": corr["domain_distance"],
            "analogy_score": corr["analogy_score"],
            "white_space_novelty": corr["white_space_novelty"],
            "opportunity_score": corr["opportunity_score"],
            "maturity_stage": corr["maturity_stage"],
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
            candidate_domains=candidates,
            papers_a=papers_a,
            papers_b=papers_b,
            intersection_papers=inter_papers,
            intersection_count=count_inter,
            domain_a_signature=corr["domain_a_signature"],
            domain_b_signature=corr["domain_b_signature"],
            domain_distance=corr["domain_distance"],
            analogy_score=corr["analogy_score"],
            white_space_novelty=corr["white_space_novelty"],
            opportunity_score=corr["opportunity_score"],
            maturity_stage=corr["maturity_stage"],
            mechanism_matches=corr["mechanism_matches"],
            bridges=corr["bridges"],
            limitation_method_pairs=lim_method_pairs,
            clusters=corr["clusters"],
            claims=claims,
            contradictions=contradictions,
            gaps=corr["gaps"],
            opportunities=opportunities,
            graph_nodes=corr["graph_nodes"],
            graph_edges=corr["graph_edges"],
            summary_metrics=summary_metrics,
        )
