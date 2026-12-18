import re
from .models import CopilotRequest, CopilotResponse, CopilotAction, ActionType

class CopilotEngine:
    def process(self, request: CopilotRequest) -> CopilotResponse:
        query = request.query.lower()
        ctx = request.context
        
        actions = []
        cited_evidence_ids = []
        cited_paper_ids = []
        markdown_text = ""
        confidence = 0.0

        # Heuristic Intent 1: Explain active contradiction
        if "explain" in query and "contradiction" in query and ctx.active_node_type == "Contradiction":
            evidence_pkg = request.packages.get("evidencePackage", {})
            contradictions = evidence_pkg.get("contradictions", [])
            
            # Find the exact contradiction from context
            target = next((c for c in contradictions if c.get("id") == ctx.active_node_id), None)
            
            if target:
                ev = target.get("evidence")
                if isinstance(ev, dict) and "claim_1" in ev and "claim_2" in ev:
                    c1 = ev["claim_1"]
                    c2 = ev["claim_2"]
                    p1 = c1.get("source_paper_id") or c1.get("source_id") or "unknown"
                    p2 = c2.get("source_paper_id") or c2.get("source_id") or "unknown"
                    markdown_text = f"This contradiction arises because **{p1}** and **{p2}** present conflicting findings.\n\n"
                    markdown_text += f"> **Claim 1:** {c1.get('text', '')}\n\n"
                    markdown_text += f"> **Claim 2:** {c2.get('text', '')}\n\n"
                    markdown_text += "I have highlighted both source papers in your Knowledge Graph for review."
                    cited_paper_ids.extend([p1, p2])
                    cited_evidence_ids.extend([
                        cid for cid in [c1.get("id"), c2.get("id")] if cid
                    ])
                else:
                    supp = target.get("supporting_papers", [])
                    contra = target.get("contradicting_papers", [])
                    markdown_text = f"This contradiction was flagged with confidence **{target.get('confidence', 0):.0%}**.\n\n"
                    markdown_text += f"> {ev or target.get('description', '')}\n\n"
                    cited_paper_ids.extend(list(supp) + list(contra))
                    if target.get("id"):
                        cited_evidence_ids.append(target["id"])
                confidence = float(target.get("confidence", 0.9))

                # Emit UI Action
                if cited_paper_ids:
                    actions.append(CopilotAction(
                        action_type=ActionType.HIGHLIGHT_GRAPH,
                        payload={"node_ids": cited_paper_ids}
                    ))
            else:
                markdown_text = "I could not locate the specific contradiction in the Evidence Package."
                confidence = 0.0
                
        # Heuristic Intent 2: Search more papers (Planner Delegation)
        elif "search more papers" in query or "find more" in query:
            markdown_text = "I am instructing the Planner Agent to execute another pass through the Research Agent to expand the corpus."
            confidence = 1.0
            actions.append(CopilotAction(
                action_type=ActionType.DELEGATE_PLANNER,
                payload={"agent": "ResearchAgent", "command": "expand_corpus"}
            ))
            
        # Fallback
        else:
            markdown_text = "My context is strictly bound to the generated Invenio packages. Please select a node in the Knowledge Graph or Workspace, or ask me to explain a specific contradiction, hypothesis, or claim."
            confidence = 1.0

        return CopilotResponse(
            markdown_text=markdown_text,
            cited_evidence_ids=cited_evidence_ids,
            cited_paper_ids=cited_paper_ids,
            confidence=confidence,
            actions=actions
        )
