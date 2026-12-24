import asyncio
import datetime
import json
import logging
import time
import uuid
from typing import Dict, Optional

from app.core.store import Store, get_store, is_serverless
from app.workflow.engine import WorkflowEngine
from app.workflow.models import ExecutionLog, WorkflowRun

logger = logging.getLogger(__name__)

RECORD_TTL_SECONDS = 7 * 24 * 3600
# An unfinished run that has not been saved for this long lost its process.
STALE_AFTER_SECONDS = 180


class WorkflowService:
    def __init__(self, store: Store):
        self._store = store
        # Runs executing in this process; everything else is read from the store.
        self._active: Dict[str, WorkflowRun] = {}
        self._tasks: Dict[str, asyncio.Task] = {}

    async def start_workflow(self, query: str, domain_b: Optional[str] = None, auto_discover: bool = True) -> str:
        run = WorkflowRun(id=str(uuid.uuid4()), query=query, domain_b=domain_b, auto_discover=auto_discover)
        self._active[run.id] = run
        if is_serverless():
            # Background work may be frozen after the response, so finish first.
            await self._execute(run)
        else:
            task = asyncio.create_task(self._execute(run))
            self._tasks[run.id] = task  # keep a reference so it is not garbage collected
            task.add_done_callback(lambda _: self._tasks.pop(run.id, None))
        return run.id

    async def get_run(self, run_id: str) -> Optional[WorkflowRun]:
        active = self._active.get(run_id)
        if active is not None:
            task = self._tasks.get(run_id)
            if task is not None and active.status in ("completed", "failed"):
                # Report the end only once it is saved, so other workers agree.
                await asyncio.wait({task})
            return active
        raw = await self._store.get(f"run:{run_id}")
        if raw is None:
            return None
        record = json.loads(raw)
        run = WorkflowRun.model_validate(record["run"])
        if run.status in ("pending", "running") and time.time() - record["saved_at"] > STALE_AFTER_SECONDS:
            self._mark_interrupted(run)
        return run

    async def _execute(self, run: WorkflowRun) -> None:
        await self._save(run)
        await WorkflowEngine(run, on_update=lambda: self._save(run)).execute()
        if await self._save(run):
            self._active.pop(run.id, None)

    async def _save(self, run: WorkflowRun) -> bool:
        try:
            record = json.dumps({"saved_at": time.time(), "run": run.model_dump(mode="json")})
            await self._store.set(f"run:{run.id}", record, RECORD_TTL_SECONDS)
            return True
        except Exception as e:
            # Storage trouble must not kill the research itself; the run stays in memory.
            logger.error(f"Could not save workflow run {run.id}: {e}")
            return False

    @staticmethod
    def _mark_interrupted(run: WorkflowRun) -> None:
        message = "Run interrupted: the server stopped before it finished. Please start it again."
        run.status = "failed"
        run.end_time = datetime.datetime.now(datetime.timezone.utc).isoformat()
        node_id = run.nodes[0].id if run.nodes else "workflow"
        for node in run.nodes:
            if node.status == "running":
                node.status, node.error, node_id = "failed", message, node.id
        run.logs.append(ExecutionLog(level="error", message=message, node_id=node_id))


_service: Optional[WorkflowService] = None


def get_workflow_service() -> WorkflowService:
    global _service
    if _service is None:
        _service = WorkflowService(get_store())
    return _service
