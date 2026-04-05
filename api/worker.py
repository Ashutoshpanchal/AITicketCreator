"""Background worker for async pipeline execution."""

import logging
from typing import Any

from api.graph.workflow import build_workflow
from api.services.db import update_job_status

logger = logging.getLogger(__name__)


async def run_pipeline_job(
    job_id: str,
    project_name: str,
    brief_doc: str,
    database_url: str,
) -> dict[str, Any]:
    """Run the full planning pipeline as a background job.

    Updates job status at start, completion, and on failure.

    Args:
        job_id: UUID string of the background job record.
        project_name: Name of the project being planned.
        brief_doc: Project brief document text.
        database_url: Database connection URL for job status updates.

    Returns:
        Final workflow state dictionary.

    Raises:
        Exception: Re-raises any unhandled exception after updating job status.
    """
    logger.info("Starting pipeline job %s for project '%s'.", job_id, project_name)

    await update_job_status(database_url, job_id, "running")

    initial_state: dict[str, Any] = {
        "project_name": project_name,
        "brief_doc": brief_doc,
        "planning_id": None,
        "plan_json": None,
        "needs_clarification": False,
        "clarification_questions": [],
        "tasks": [],
        "net_new_tasks": [],
        "validation_errors": [],
        "pushed_tasks": [],
        "failed_tasks": [],
        "retry_count": 0,
        "status": "started",
        "job_id": job_id,
    }

    try:
        workflow = build_workflow()
        final_state: dict[str, Any] = await workflow.ainvoke(initial_state)

        logger.info(
            "Pipeline job %s completed with status '%s'.",
            job_id,
            final_state.get("status"),
        )

        serialisable_result = {
            k: v for k, v in final_state.items()
            if isinstance(v, (str, int, float, bool, list, dict, type(None)))
        }

        await update_job_status(database_url, job_id, "completed", result=serialisable_result)
        return final_state

    except Exception as exc:
        error_msg = f"{type(exc).__name__}: {exc}"
        logger.exception("Pipeline job %s failed: %s", job_id, error_msg)
        await update_job_status(database_url, job_id, "failed", error=error_msg)
        raise
