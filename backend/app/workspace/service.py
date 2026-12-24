from typing import Any, List, Optional

from app.core.store import Store, get_store
from app.workflow.service import RECORD_TTL_SECONDS, WorkflowService, get_workflow_service
from app.workspace.models import Insight, ReportSection, WorkspaceSession


def _to_dict(obj: Any) -> Any:
    if hasattr(obj, "model_dump"):
        return obj.model_dump()
    if hasattr(obj, "dict"):
        return obj.dict()
    return obj


def _to_dict_list(items: List[Any]) -> List[Any]:
    return [_to_dict(o) for o in (items or [])]


class WorkspaceService:
    def __init__(self, store: Store, workflows: WorkflowService):
        self._store = store
        self._workflows = workflows

    async def generate_from_run(self, run_id: str) -> str:
        run = await self._workflows.get_run(run_id)
        if not run:
            raise ValueError(f"Workflow run {run_id} not found")
        if run.status != "completed":
            raise ValueError(f"Workflow run {run_id} has not completed (status: {run.status})")

        snapshot = run.state_snapshot or {}
        domain_a = snapshot.get("domain_a", run.query)
        domain_b = snapshot.get("domain_b", "")
        mode = snapshot.get("mode", "auto")
        inter_count = snapshot.get("intersection_count")
        distance = snapshot.get("domain_distance", 0.0)
        analogy = snapshot.get("analogy_score", 0.0)
        white_space = snapshot.get("white_space_novelty")
        opp_score = snapshot.get("opportunity_score", 0.0)
        maturity = snapshot.get("maturity_stage", "unverified")

        papers_a = _to_dict_list(snapshot.get("papers_a", []))
        papers_b = _to_dict_list(snapshot.get("papers_b", []))
        inter_papers = _to_dict_list(snapshot.get("intersection_papers", []))
        paper_sides = snapshot.get("paper_sides", {})

        # Attach domain side metadata onto each paper record for the UI
        raw_papers = []
        seen = set()
        for p in papers_a + papers_b + inter_papers:
            pid = p.get("id")
            if pid and pid in seen:
                continue
            if pid:
                seen.add(pid)
            meta = paper_sides.get(pid, {})
            p_copy = dict(p)
            p_copy["domain_side"] = meta.get("side", "A")
            p_copy["domain_label"] = meta.get("domain", domain_a)
            raw_papers.append(p_copy)

        mech_matches = _to_dict_list(snapshot.get("mechanism_matches", []))
        bridges = _to_dict_list(snapshot.get("bridges", []))
        lim_method_pairs = _to_dict_list(snapshot.get("limitation_method_pairs", []))
        clusters = _to_dict_list(snapshot.get("clusters", []))
        candidates = _to_dict_list(snapshot.get("candidate_domains", []))
        gaps = _to_dict_list(snapshot.get("gaps", []))
        opportunities = _to_dict_list(snapshot.get("opportunities", []))
        claims = _to_dict_list(snapshot.get("claims", []))
        contradictions = _to_dict_list(snapshot.get("contradictions", []))
        sig_a = _to_dict(snapshot.get("domain_a_signature", {}))
        sig_b = _to_dict(snapshot.get("domain_b_signature", {}))

        # Build REAL grounded report sections (zero boilerplate!)
        title_pair = f"{domain_a.title()} × {domain_b.title()}" if domain_b else domain_a.title()
        if inter_count is None or white_space is None:
            novelty_line = "- **White-Space Novelty:** unverified (OpenAlex did not return a joint paper count)\n"
        else:
            novelty_line = (
                f"- **White-Space Novelty:** {white_space:.0%} "
                f"(**{inter_count:,}** existing joint works indexed in OpenAlex — *{maturity}*)\n"
            )
        summary_content = (
            f"Cross-domain discovery ({'Auto-Discovery' if mode == 'auto' else 'Explicit Pair'}) "
            f"analyzed **{title_pair}** across **{len(raw_papers)} real papers** "
            f"({len(papers_a)} in {domain_a}, {len(papers_b)} in {domain_b}, {len(inter_papers)} intersection).\n\n"
            f"- **Domain Distance:** {distance:.0%} (higher = more disparate fields)\n"
            f"- **Structural Analogy Score:** {analogy:.0%} ({len(mech_matches)} shared mechanism families)\n"
            f"{novelty_line}"
            f"- **Composite Opportunity Score:** {opp_score:.0%}"
        )

        cluster_lines = []
        for cl in clusters:
            cluster_lines.append(f"- **{cl.get('domain', '').title()} — {cl.get('name')}** ({len(cl.get('paper_ids', []))} papers): {', '.join(cl.get('top_terms', []))}")
        landscape_content = (
            f"Top concepts in **{domain_a.title()}**: {', '.join(sig_a.get('top_concepts', [])[:6]) or 'n/a'}.\n\n"
            f"Top concepts in **{domain_b.title()}**: {', '.join(sig_b.get('top_concepts', [])[:6]) or 'n/a'}.\n\n"
            + ("### Discovered Topic Clusters\n" + "\n".join(cluster_lines) if cluster_lines else "")
        )

        bridge_insights = [
            Insight(
                type="correlation",
                title=f"{b['source_title'][:55]} ↔ {b['target_title'][:55]}",
                description=b["explanation"],
                confidence=float(b["combined_score"]),
                related_paper_ids=[b["source_paper_id"], b["target_paper_id"]],
                reasoning=(
                    f"Mechanism score: {b['mechanism_score']:.0%} | Semantic analogy: {b['semantic_score']:.0%}. "
                    f"A excerpt: \"{b.get('excerpt_a', '')[:120]}\" | B excerpt: \"{b.get('excerpt_b', '')[:120]}\""
                ),
            )
            for b in bridges[:6]
        ]

        gap_insights = [
            Insight(
                type="gap",
                title=g["title"],
                description=g["description"],
                confidence=float(g["confidence"]),
                related_paper_ids=g.get("relevant_node_ids", []),
                reasoning=g["reason"],
            )
            for g in gaps
        ]

        opp_insights = [
            Insight(
                type="opportunity",
                title=o["title"],
                description=f"{o['summary']} Hypothesis: {o['hypothesis']}",
                confidence=float(o["opportunity_score"]),
                related_paper_ids=(o.get("supporting_papers_a", []) + o.get("supporting_papers_b", [])),
                reasoning=f"Question: {o['research_question']} | Protocol: {o['experimental_protocol']}",
            )
            for o in opportunities
        ]

        sections = [
            ReportSection(title="Executive Summary", type="summary", content=summary_content),
            ReportSection(title="Cross-Domain Landscape & Clusters", type="landscape", content=landscape_content),
            ReportSection(
                title="Shared Structural Mechanisms & Bridges",
                type="correlation",
                content=(
                    f"Identified **{len(mech_matches)} shared mechanism families** and **{len(bridges)} direct paper-to-paper bridges** "
                    f"connecting {domain_a} and {domain_b}."
                ),
                insights=bridge_insights,
            ),
            ReportSection(
                title="Structural Research Gaps",
                type="gaps",
                content=f"Detected **{len(gaps)} structural gaps** and **{len(lim_method_pairs)} limitation→method transfer matches** across domains.",
                insights=gap_insights,
            ),
            ReportSection(
                title="Novel Research Opportunities & Hypotheses",
                type="opportunities",
                content=f"Synthesized **{len(opportunities)} falsifiable hypotheses** scored on domain distance, structural analogy, and white-space novelty.",
                insights=opp_insights,
            ),
        ]

        graph_data = {
            "nodes": _to_dict_list(snapshot.get("nodes", [])),
            "edges": _to_dict_list(snapshot.get("edges", [])),
            "gaps": gaps,
            "opportunities": opportunities,
        }
        evidence_data = {
            "claims": claims,
            "contradictions": contradictions,
            "limitation_method_pairs": lim_method_pairs,
        }
        cross_domain_data = {
            "mode": mode,
            "domain_a": domain_a,
            "domain_b": domain_b,
            "domain_a_signature": sig_a,
            "domain_b_signature": sig_b,
            "candidate_domains": candidates,
            "mechanism_matches": mech_matches,
            "bridges": bridges,
            "clusters": clusters,
            "opportunities": opportunities,
            "intersection_count": inter_count,
            "domain_distance": distance,
            "analogy_score": analogy,
            "white_space_novelty": white_space,
            "opportunity_score": opp_score,
            "maturity_stage": maturity,
        }

        workspace = WorkspaceSession(
            run_id=run_id,
            query=run.query,
            sections=sections,
            graph_data=graph_data,
            evidence_data=evidence_data,
            cross_domain_data=cross_domain_data,
            raw_papers=raw_papers,
        )
        await self._store.set(f"workspace:{workspace.id}", workspace.model_dump_json(), RECORD_TTL_SECONDS)
        return workspace.id

    async def get_workspace(self, workspace_id: str) -> Optional[WorkspaceSession]:
        raw = await self._store.get(f"workspace:{workspace_id}")
        return WorkspaceSession.model_validate_json(raw) if raw else None


_service: Optional[WorkspaceService] = None


def get_workspace_service() -> WorkspaceService:
    global _service
    if _service is None:
        _service = WorkspaceService(get_store(), get_workflow_service())
    return _service
