"""Background worker for async pipeline execution."""

import logging
from typing import Any

from api.graph.workflow import build_workflow
from api.services.db import update_job_status

logger = logging.getLogger(__name__)


def _get_langfuse_trace(job_id: str, project_name: str) -> Any | None:
    """Create a Langfuse trace for this pipeline run, or return None."""
    from api.config import get_settings
    settings = get_settings()
    if not settings.langfuse_public_key or not settings.langfuse_secret_key:
        return None
    try:
        from langfuse import Langfuse  # type: ignore[import]
        lf = Langfuse(
            public_key=settings.langfuse_public_key,
            secret_key=settings.langfuse_secret_key,
            host=settings.langfuse_host,
        )
        return lf.trace(
            id=job_id,
            name="pipeline",
            metadata={"project_name": project_name},
        )
    except Exception:
        logger.debug("Langfuse trace init failed — continuing without tracing.")
        return None


async def run_pipeline_job(
    job_id: str,
    project_name: str,
    brief_doc: str,
    database_url: str,
) -> dict[str, Any]:
    """Run the full planning pipeline as a background job.

    Updates job status at start, completion, and on failure.
    Emits a top-level Langfuse trace when credentials are configured.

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

    trace = _get_langfuse_trace(job_id, project_name)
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

        if trace is not None:
            try:
                trace.update(output={"status": final_state.get("status")})
            except Exception:
                pass

        return final_state

    except Exception as exc:
        error_msg = f"{type(exc).__name__}: {exc}"
        logger.exception("Pipeline job %s failed: %s", job_id, error_msg)
        await update_job_status(database_url, job_id, "failed", error=error_msg)

        if trace is not None:
            try:
                trace.update(output={"error": error_msg}, level="ERROR")
            except Exception:
                pass

        raise
