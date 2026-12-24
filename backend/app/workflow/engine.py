import datetime
import time
from typing import Any, Awaitable, Callable, Dict, List, Optional

from app.workflow.models import ExecutionLog, WorkflowNodeState, WorkflowRun
from app.workflow.nodes import (
    AnalogyCorrelationNode,
    BaseNode,
    DomainScoutNode,
    EvidenceNode,
    HypothesisNode,
    ReportNode,
    ResearchSearchNode,
)


class WorkflowEngine:
    def __init__(self, run: WorkflowRun, on_update: Optional[Callable[[], Awaitable[Any]]] = None):
        self.run = run
        self.on_update = on_update
        self.state: Dict[str, Any] = {
            "query": run.query,
            "domain_b": run.domain_b,
            "auto_discover": run.auto_discover,
        }

        self.nodes: List[BaseNode] = [
            DomainScoutNode(),
            ResearchSearchNode(),
            AnalogyCorrelationNode(),
            EvidenceNode(),
            HypothesisNode(),
            ReportNode(),
        ]

        for n in self.nodes:
            self.run.nodes.append(
                WorkflowNodeState(
                    id=n.id,
                    type=n.type,
                    label=n.label,
                    status="pending",
                )
            )

    def _log(self, level: str, message: str, node_id: str):
        self.run.logs.append(ExecutionLog(level=level, message=message, node_id=node_id))

    async def execute(self):
        self.run.status = "running"

        for i, executor in enumerate(self.nodes):
            node_state = self.run.nodes[i]
            node_state.status = "running"
            node_state.start_time = datetime.datetime.now(datetime.timezone.utc).isoformat()

            start_ms = time.time()
            self._log("info", f"Starting {executor.label}...", executor.id)
            if self.on_update:
                await self.on_update()

            try:
                outputs, confidence, message = await executor.execute(self.state)

                for k, v in outputs.items():
                    self.state[k] = v

                node_state.outputs = {
                    k: (len(v) if isinstance(v, (list, dict)) else str(v)[:120])
                    for k, v in outputs.items()
                    if k != "papers_a_initial"
                }
                node_state.confidence = confidence
                node_state.status = "completed"
                self._log("success", message, executor.id)

            except Exception as e:
                node_state.status = "failed"
                node_state.error = str(e)
                self.run.status = "failed"
                self._log("error", f"Failed: {str(e)}", executor.id)
                break

            finally:
                node_state.end_time = datetime.datetime.now(datetime.timezone.utc).isoformat()
                node_state.execution_ms = int((time.time() - start_ms) * 1000)

        if self.run.status != "failed":
            self.run.status = "completed"
            self.run.summary = self.state.get("summary", {})
            self.run.state_snapshot = {
                k: v for k, v in self.state.items() if k != "papers_a_initial"
            }

        self.run.end_time = datetime.datetime.now(datetime.timezone.utc).isoformat()
