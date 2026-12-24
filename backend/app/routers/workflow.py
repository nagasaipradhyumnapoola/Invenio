from fastapi import APIRouter, Depends, HTTPException
from app.core.rate_limit import limit_discovery
from app.schemas.workflow import RunWorkflowRequest, RunWorkflowResponse, WorkflowStatusResponse
from app.workflow.service import WorkflowService, get_workflow_service

router = APIRouter()

@router.post("/run", response_model=RunWorkflowResponse, dependencies=[Depends(limit_discovery)])
async def run_workflow(
    request: RunWorkflowRequest,
    service: WorkflowService = Depends(get_workflow_service)
) -> RunWorkflowResponse:
    """Starts an asynchronous cross-domain research workflow."""
    if not request.query.strip():
        raise HTTPException(status_code=400, detail="Query cannot be empty")
    run_id = await service.start_workflow(
        query=request.query.strip(),
        domain_b=request.domain_b.strip() if request.domain_b else None,
        auto_discover=request.auto_discover,
    )
    return RunWorkflowResponse(run_id=run_id)

@router.get("/status/{run_id}", response_model=WorkflowStatusResponse)
async def get_workflow_status(
    run_id: str,
    service: WorkflowService = Depends(get_workflow_service)
) -> WorkflowStatusResponse:
    """Retrieves the real-time status and logs of a workflow run."""
    run = await service.get_run(run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Workflow run not found")
        
    return WorkflowStatusResponse(run=run)
