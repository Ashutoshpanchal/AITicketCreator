"""FastAPI router for planning endpoints."""

import logging
from pathlib import Path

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

router = APIRouter(tags=["planning"])

_SAMPLE_PROJECT = "sample-project"


def _load_defaults(settings: object) -> tuple[str, str]:
    """Read project_name and brief_doc from the sample-project brief file.

    Args:
        settings: Application settings (provides projects_dir).

    Returns:
        Tuple of (project_name, brief_doc).

    Raises:
        HTTPException: If the sample brief file cannot be read.
    """
    brief_path = Path(settings.projects_dir) / _SAMPLE_PROJECT / "brief.md"  # type: ignore[attr-defined]
    try:
        brief_doc = brief_path.read_text(encoding="utf-8")
    except OSError as exc:
        raise HTTPException(
            status_code=422,
            detail=f"No brief_doc provided and could not read default brief: {exc}",
        ) from exc
    return _SAMPLE_PROJECT, brief_doc


async def _dispatch(
    project_name: str,
    brief_doc: str,
    background_tasks: BackgroundTasks,
    settings: object,
) -> RunPipelineResponse:
    """Create a job record and enqueue the pipeline.

    Args:
        project_name: Project name to plan.
        brief_doc: Brief document text.
        background_tasks: FastAPI background task manager.
        settings: Application settings.

    Returns:
        RunPipelineResponse with job_id.
    """
    try:
        job_data = await create_job(settings.database_url)  # type: ignore[attr-defined]
    except Exception as exc:
        logger.exception("Failed to create job: %s", exc)
        raise HTTPException(status_code=500, detail="Failed to create pipeline job") from exc

    job_id: str = job_data.get("id", "")

    background_tasks.add_task(
        run_pipeline_job,
        job_id=job_id,
        project_name=project_name,
        brief_doc=brief_doc,
        database_url=settings.database_url,  # type: ignore[attr-defined]
    )

    logger.info("Dispatched pipeline job %s for project '%s'.", job_id, project_name)
    return RunPipelineResponse(
        job_id=job_id,
        status="accepted",
        message=f"Pipeline job {job_id} accepted and running in background.",
    )


@router.post("/api/run", response_model=RunPipelineResponse, status_code=202)
@router.post("/api/planning/run", response_model=RunPipelineResponse, status_code=202)
async def run_pipeline(
    background_tasks: BackgroundTasks,
    body: RunPipelineRequest | None = None,
) -> RunPipelineResponse:
    """Trigger the AI planning pipeline as a background job.

    When called without a body (or with missing fields) the API reads
    ``projects/sample-project/brief.md`` as the default brief.

    Args:
        background_tasks: FastAPI background task manager.
        body: Optional request body with project_name and brief_doc.

    Returns:
        RunPipelineResponse with job_id and accepted status.

    Raises:
        HTTPException: 422 if default brief file is missing, 500 on DB error.
    """
    settings = get_settings()

    if body is None or not body.project_name or not body.brief_doc:
        project_name, brief_doc = _load_defaults(settings)
        if body is not None:
            project_name = body.project_name or project_name
            brief_doc = body.brief_doc or brief_doc
    else:
        project_name = body.project_name
        brief_doc = body.brief_doc

    return await _dispatch(project_name, brief_doc, background_tasks, settings)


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
