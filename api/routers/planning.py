"""FastAPI router for planning endpoints."""

import logging

from fastapi import APIRouter, BackgroundTasks, HTTPException

from api.config import get_settings
from api.schemas.planning import (
    JobStatusResponse,
    PlanningResponse,
    RunPipelineRequest,
    RunPipelineResponse,
)
from api.services.db import create_job, get_job_status, get_planning_by_name
from api.worker import run_pipeline_job

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/planning", tags=["planning"])


@router.post("/run", response_model=RunPipelineResponse, status_code=202)
async def run_pipeline(
    body: RunPipelineRequest,
    background_tasks: BackgroundTasks,
) -> RunPipelineResponse:
    """Trigger the AI planning pipeline as a background job.

    Creates a job record, enqueues the pipeline, and immediately returns
    the job_id for polling.

    Args:
        body: Request body with project_name and brief_doc.
        background_tasks: FastAPI background task manager.

    Returns:
        RunPipelineResponse with job_id and accepted status.

    Raises:
        HTTPException: If job creation fails.
    """
    settings = get_settings()
    try:
        job_data = await create_job(settings.database_url)
    except Exception as exc:
        logger.exception("Failed to create job: %s", exc)
        raise HTTPException(status_code=500, detail="Failed to create pipeline job") from exc

    job_id: str = job_data.get("id", "")

    background_tasks.add_task(
        run_pipeline_job,
        job_id=job_id,
        project_name=body.project_name,
        brief_doc=body.brief_doc,
        database_url=settings.database_url,
    )

    logger.info("Dispatched pipeline job %s for project '%s'.", job_id, body.project_name)
    return RunPipelineResponse(
        job_id=job_id,
        status="accepted",
        message=f"Pipeline job {job_id} accepted and running in background.",
    )


@router.get("/status/{job_id}", response_model=JobStatusResponse)
async def get_job_status_endpoint(job_id: str) -> JobStatusResponse:
    """Poll the status of a running or completed pipeline job.

    Args:
        job_id: UUID of the job to query.

    Returns:
        JobStatusResponse with current status and optional result/error.

    Raises:
        HTTPException: If the job is not found or retrieval fails.
    """
    settings = get_settings()
    try:
        data = await get_job_status(settings.database_url, job_id)
    except Exception as exc:
        logger.exception("Failed to get job status for %s: %s", job_id, exc)
        raise HTTPException(status_code=500, detail="Failed to retrieve job status") from exc

    if data.get("status") == "not_found":
        raise HTTPException(status_code=404, detail=f"Job {job_id} not found")

    return JobStatusResponse(
        job_id=job_id,
        status=data.get("status", "unknown"),
        result=data.get("result"),
        error=data.get("error"),
    )


@router.get("/{project_name}", response_model=PlanningResponse)
async def get_planning(project_name: str) -> PlanningResponse:
    """Retrieve the latest planning record for a project.

    Args:
        project_name: Name of the project to look up.

    Returns:
        PlanningResponse with the planning record data.

    Raises:
        HTTPException: If the planning record is not found or retrieval fails.
    """
    settings = get_settings()
    try:
        data = await get_planning_by_name(settings.database_url, project_name)
    except Exception as exc:
        logger.exception("Failed to get planning for project '%s': %s", project_name, exc)
        raise HTTPException(status_code=500, detail="Failed to retrieve planning") from exc

    if not data or data.get("error"):
        raise HTTPException(
            status_code=404, detail=f"Planning for project '{project_name}' not found"
        )

    return PlanningResponse(
        id=data.get("id", ""),
        project_name=data.get("project_name", ""),
        brief_doc=data.get("brief_doc", ""),
        brief_hash=data.get("brief_hash", ""),
        version=data.get("version", 1),
        parent_id=data.get("parent_id"),
        plan_json=data.get("plan_json"),
        status=data.get("status", "unknown"),
        created_at=data.get("created_at", ""),
        updated_at=data.get("updated_at", ""),
    )
