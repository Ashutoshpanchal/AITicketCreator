"""Pydantic schemas for planning API endpoints."""

from typing import Any, Optional

from pydantic import BaseModel


class RunPipelineRequest(BaseModel):
    """Request body for triggering the planning pipeline."""

    project_name: str
    brief_doc: str


class RunPipelineResponse(BaseModel):
    """Response returned when a pipeline job is accepted."""

    job_id: str
    status: str
    message: str


class JobStatusResponse(BaseModel):
    """Response for polling a background job's status."""

    job_id: str
    status: str
    result: Optional[dict[str, Any]] = None
    error: Optional[str] = None


class PlanningResponse(BaseModel):
    """Full planning record representation."""

    id: str
    project_name: str
    brief_doc: str
    brief_hash: str
    version: int
    parent_id: Optional[str] = None
    plan_json: Optional[dict[str, Any]] = None
    status: str
    created_at: str
    updated_at: str
