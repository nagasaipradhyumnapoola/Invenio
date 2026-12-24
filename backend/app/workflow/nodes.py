"""
Real 6-Agent Cross-Domain Workflow Nodes.

Pipeline:
  1. DomainScoutNode          — Parses A/B or auto-discovers distant correlated domains via structural mechanisms
  2. MultiDomainResearchNode  — Parallel federated search for A, B, and intersection A∩B + OpenAlex density counts
  3. AnalogyCorrelationNode   — Domain distance, mechanism signatures, domain-filtered TF-IDF analogy, named clusters & KG
  4. EvidenceNoveltyNode      — Real abstract claims, A-limitation ↔ B-method transfer pairs, polarity contradictions
  5. HypothesisSynthesisNode  — Transparent opportunity scoring, maturity stage & falsifiable research hypotheses
  6. ReportNode               — Compiles final summary metrics for Workspace & Report Studio
"""

from typing import Any, Dict, List, Tuple

from app.cross_domain.agents import (
    AnalogyCorrelationAgent,
    DomainScoutAgent,
    EvidenceNoveltyAgent,
    HypothesisSynthesisAgent,
    MultiDomainResearchAgent,
    format_joint_count,
)
from app.cross_domain.mechanisms import parse_domain_query


class BaseNode:
    def __init__(self, id: str, label: str, type: str):
        self.id = id
        self.label = label
        self.type = type

    async def execute(self, state: Dict[str, Any]) -> Tuple[Dict[str, Any], float, str]:
        """Executes the node logic. Returns: (outputs, confidence, copilot_message)."""
        raise NotImplementedError


class DomainScoutNode(BaseNode):
    def __init__(self):
        super().__init__("node_planner", "Domain Scout Agent", "planner")
        self.scout = DomainScoutAgent()
        self.researcher = MultiDomainResearchAgent()

    async def execute(self, state: Dict[str, Any]) -> Tuple[Dict[str, Any], float, str]:
        raw_query = (state.get("query") or "").strip()
        if not raw_query:
            raise ValueError("Research query cannot be empty")
        domain_b_input = state.get("domain_b")
        auto_discover = bool(state.get("auto_discover", True))

        domain_a, parsed_b = parse_domain_query(raw_query, domain_b_input)
        mode = "pair" if parsed_b else "auto"

        papers_a = await self.researcher.fetch_corpus(domain_a, limit=16)
        _, candidates, swanson_bridges = await self.scout.discover_candidates(domain_a, papers_a, top_k=5)

        if parsed_b:
            chosen_b = parsed_b
            msg = (
                f"Paired distant domains: '{domain_a}' ↔ '{chosen_b}'. "
                f"Also spotted {len(candidates)} atlas candidates and {len(swanson_bridges)} open-world Swanson pivots."
            )
        elif auto_discover and candidates:
            chosen_b = candidates[0].domain
            top_mechs = ", ".join(candidates[0].shared_mechanisms[:2]) or "structural primitives"
            msg = (
                f"Auto-discovered distant domain '{chosen_b}' for '{domain_a}' "
                f"(shared: {top_mechs}; {format_joint_count(candidates[0].existing_intersection_count)})."
            )
        elif swanson_bridges:
            chosen_b = swanson_bridges[0].target_field
            msg = f"Swanson ABC pivot discovered '{chosen_b}' via '{swanson_bridges[0].b_term}'."
        else:
            chosen_b = "statistical physics"
            msg = f"Defaulted to distant comparison domain '{chosen_b}' for '{domain_a}'."

        return (
            {
                "mode": mode,
                "domain_a": domain_a,
                "domain_b": chosen_b,
                "papers_a_initial": papers_a,
                "candidate_domains": candidates,
                "swanson_bridges": swanson_bridges,
            },
            0.94,
            msg,
        )


class ResearchSearchNode(BaseNode):
    def __init__(self):
        super().__init__("node_research", "Multi-Domain Research Agent", "research")
        self.researcher = MultiDomainResearchAgent()

    async def execute(self, state: Dict[str, Any]) -> Tuple[Dict[str, Any], float, str]:
        domain_a = state["domain_a"]
        domain_b = state["domain_b"]
        pre_a = state.get("papers_a_initial")

        papers_a, papers_b, inter_papers, count_a, count_b, count_inter, trend = await self.researcher.fetch_pair(
            domain_a=domain_a,
            domain_b=domain_b,
            limit_per_domain=16,
            intersection_limit=10,
            pre_fetched_a=pre_a,
        )

        # Combine papers annotated with their side via a lightweight metadata dict
        all_papers = papers_a + papers_b + inter_papers
        paper_sides = {}
        for p in papers_a:
            paper_sides[p.id] = {"side": "A", "domain": domain_a}
        for p in papers_b:
            paper_sides[p.id] = {"side": "B", "domain": domain_b}
        for p in inter_papers:
            paper_sides[p.id] = {"side": "bridge", "domain": f"{domain_a} × {domain_b}"}

        return (
            {
                "papers_a": papers_a,
                "papers_b": papers_b,
                "intersection_papers": inter_papers,
                "papers": all_papers,
                "paper_sides": paper_sides,
                "count_a": count_a,
                "count_b": count_b,
                "intersection_count": count_inter,
                "intersection_trend": trend,
            },
            0.95,
            (
                f"Fetched {len(papers_a)} '{domain_a}' papers, {len(papers_b)} '{domain_b}' papers, "
                f"and {len(inter_papers)} intersection papers (OpenAlex index: {format_joint_count(count_inter)})."
            ),
        )


class AnalogyCorrelationNode(BaseNode):
    def __init__(self):
        super().__init__("node_correlation", "Structural Analogy Agent", "correlation")
        self.agent = AnalogyCorrelationAgent()

    async def execute(self, state: Dict[str, Any]) -> Tuple[Dict[str, Any], float, str]:
        domain_a = state["domain_a"]
        domain_b = state["domain_b"]
        papers_a = state.get("papers_a", [])
        papers_b = state.get("papers_b", [])

        if not papers_a and not papers_b:
            raise ValueError("No papers retrieved for either domain.")

        res = self.agent.analyze(
            domain_a=domain_a,
            domain_b=domain_b,
            papers_a=papers_a,
            papers_b=papers_b,
            count_a=state.get("count_a"),
            count_b=state.get("count_b"),
            count_inter=state.get("intersection_count"),
        )

        top_m = res["mechanism_matches"][0].label if res["mechanism_matches"] else "none yet"
        novelty = res["white_space_novelty"]
        novelty_text = "unverified" if novelty is None else f"{novelty:.0%} ({res['maturity_stage']})"
        msg = (
            f"Distance {res['domain_distance']:.0%} | Analogy {res['analogy_score']:.0%} | "
            f"White-space {novelty_text}. "
            f"Found {len(res['mechanism_matches'])} shared mechanisms (top: {top_m}) and "
            f"{len(res['bridges'])} paper bridges."
        )
        return (
            {
                "domain_a_signature": res["domain_a_signature"],
                "domain_b_signature": res["domain_b_signature"],
                "domain_distance": res["domain_distance"],
                "analogy_score": res["analogy_score"],
                "white_space_novelty": res["white_space_novelty"],
                "opportunity_score": res["opportunity_score"],
                "maturity_stage": res["maturity_stage"],
                "mechanism_matches": res["mechanism_matches"],
                "bridges": res["bridges"],
                "clusters": res["clusters"],
                "nodes": res["graph_nodes"],
                "edges": res["graph_edges"],
                "gaps": res["gaps"],
            },
            round(min(0.96, 0.55 + 0.4 * res["analogy_score"]), 2),
            msg,
        )


class EvidenceNode(BaseNode):
    def __init__(self):
        super().__init__("node_evidence", "Evidence & Novelty Agent", "evidence")
        self.agent = EvidenceNoveltyAgent()

    async def execute(self, state: Dict[str, Any]) -> Tuple[Dict[str, Any], float, str]:
        claims, lim_method_pairs, contradictions = self.agent.analyze(
            domain_a=state["domain_a"],
            domain_b=state["domain_b"],
            papers_a=state.get("papers_a", []),
            papers_b=state.get("papers_b", []),
            mechanism_matches=state.get("mechanism_matches", []),
        )
        msg = (
            f"Extracted {len(claims)} real abstract claims, "
            f"{len(lim_method_pairs)} limitation→method transfer pairs, "
            f"and {len(contradictions)} polarity contradictions."
        )
        return (
            {
                "claims": claims,
                "limitation_method_pairs": lim_method_pairs,
                "contradictions": contradictions,
            },
            0.91,
            msg,
        )


class HypothesisNode(BaseNode):
    def __init__(self):
        super().__init__("node_hypothesis", "Hypothesis Synthesis Agent", "knowledge_graph")
        self.agent = HypothesisSynthesisAgent()

    async def execute(self, state: Dict[str, Any]) -> Tuple[Dict[str, Any], float, str]:
        opportunities = self.agent.synthesize(
            domain_a=state["domain_a"],
            domain_b=state["domain_b"],
            domain_distance=state.get("domain_distance", 0.5),
            analogy_score=state.get("analogy_score", 0.0),
            white_space_novelty=state.get("white_space_novelty"),
            opportunity_score=state.get("opportunity_score", 0.0),
            maturity_stage=state.get("maturity_stage", "unverified"),
            intersection_count=state.get("intersection_count"),
            mechanism_matches=state.get("mechanism_matches", []),
            bridges=state.get("bridges", []),
            lim_method_pairs=state.get("limitation_method_pairs", []),
            intersection_papers=state.get("intersection_papers", []),
        )
        top_title = opportunities[0].title if opportunities else "none"
        return (
            {"opportunities": opportunities},
            0.92,
            f"Synthesized {len(opportunities)} cross-domain research opportunities (top: '{top_title}').",
        )


class ReportNode(BaseNode):
    def __init__(self):
        super().__init__("node_report", "Report Compiler Agent", "report")

    async def execute(self, state: Dict[str, Any]) -> Tuple[Dict[str, Any], float, str]:
        papers = state.get("papers", [])
        gaps = state.get("gaps", [])
        opps = state.get("opportunities", [])
        bridges = state.get("bridges", [])
        mechs = state.get("mechanism_matches", [])

        summary = {
            "mode": state.get("mode", "auto"),
            "domain_a": state.get("domain_a"),
            "domain_b": state.get("domain_b"),
            "total_papers": len(papers),
            "papers_a": len(state.get("papers_a", [])),
            "papers_b": len(state.get("papers_b", [])),
            "intersection_papers": len(state.get("intersection_papers", [])),
            "existing_intersection_count": state.get("intersection_count"),
            "domain_distance": state.get("domain_distance", 0.0),
            "analogy_score": state.get("analogy_score", 0.0),
            "white_space_novelty": state.get("white_space_novelty"),
            "opportunity_score": state.get("opportunity_score", 0.0),
            "maturity_stage": state.get("maturity_stage", "unverified"),
            "shared_mechanisms_count": len(mechs),
            "bridges_found": len(bridges),
            "gaps_found": len(gaps),
            "opportunities_found": len(opps),
            "claims_extracted": len(state.get("claims", [])),
            "contradictions_found": len(state.get("contradictions", [])),
            "ready_for_report": True,
        }
        return {"summary": summary}, 0.99, "Compiled real cross-domain discovery report & workspace."
