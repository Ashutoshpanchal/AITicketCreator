"""Retry node — retries failed task pushes with exponential backoff."""

import logging

from api.graph.state import ProjectState
from api.services.tickets import retry_failed_pushes

logger = logging.getLogger(__name__)


async def retry_node(state: ProjectState) -> ProjectState:
    """Retry failed task pushes using exponential backoff.

    Args:
        state: Current workflow state.

    Returns:
        Updated workflow state with failed_tasks updated and retry_count incremented.
    """
    from api.config import get_settings
    settings = get_settings()

    current_retry_count = state.get("retry_count", 0)
    logger.info(
        "Executing retry_node for planning_id=%s (retry_count=%d).",
        state.get("planning_id"),
        current_retry_count,
    )

    result = await retry_failed_pushes(
        database_url=settings.database_url,
        planning_id=state["planning_id"],  # type: ignore[arg-type]
    )

    still_failed = result.get("still_failed", [])
    retried = result.get("retried_tasks", [])

    logger.info("Retry complete: %d recovered, %d still failed.", len(retried), len(still_failed))

    return {
        **state,  # type: ignore[misc]
        "failed_tasks": still_failed,
        "retry_count": current_retry_count + 1,
        "status": "retry_complete" if not still_failed else "retry_partial",
    }
