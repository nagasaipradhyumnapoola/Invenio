from pydantic import BaseModel, Field
from typing import Optional
from app.workflow.models import WorkflowRun

class RunWorkflowRequest(BaseModel):
    query: str = Field(..., min_length=1, description="Domain A or combined query like 'neurology + machine learning'")
    domain_b: Optional[str] = Field(None, description="Optional distant Domain B")
    auto_discover: bool = Field(True, description="Automatically discover a distant correlated domain when domain_b is omitted")

class RunWorkflowResponse(BaseModel):
    run_id: str

class WorkflowStatusResponse(BaseModel):
    run: WorkflowRun
