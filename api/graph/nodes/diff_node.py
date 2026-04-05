"""Diff node — finds net new tasks not yet in DB."""

import logging
from typing import Any

from api.graph.state import ProjectState
from api.services.db import get_task_diff

logger = logging.getLogger(__name__)


async def diff_node(state: ProjectState) -> ProjectState:
    """Compute net new tasks by comparing planned tasks against existing DB records.

    Args:
        state: Current workflow state.

    Returns:
        Updated workflow state with net_new_tasks list populated.
    """
    from api.config import get_settings
    settings = get_settings()

    logger.info("Executing diff_node for planning_id=%s.", state.get("planning_id"))

    result = await get_task_diff(settings.database_url, state["planning_id"])  # type: ignore[arg-type]

    existing_summaries: set[str] = set(result.get("existing_summaries", []))
    all_tasks: list[dict[str, Any]] = state.get("tasks") or []

    net_new_tasks = [
        t for t in all_tasks
        if t.get("summary") not in existing_summaries
    ]

    logger.info(
        "Diff: %d total, %d existing, %d net new.",
        len(all_tasks),
        len(existing_summaries),
        len(net_new_tasks),
    )

    return {
        **state,  # type: ignore[misc]
        "net_new_tasks": net_new_tasks,
        "status": "diff_complete",
    }
