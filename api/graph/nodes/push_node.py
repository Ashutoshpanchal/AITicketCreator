"""Push node — pushes net new tasks to ticket provider."""

import logging

from api.graph.state import ProjectState
from api.services.tickets import push_to_provider

logger = logging.getLogger(__name__)


async def push_node(state: ProjectState) -> ProjectState:
    """Push net new tasks to the configured ticket provider.

    Args:
        state: Current workflow state.

    Returns:
        Updated workflow state with pushed_tasks and failed_tasks populated.
    """
    from api.config import get_settings
    settings = get_settings()

    logger.info("Executing push_node for planning_id=%s.", state.get("planning_id"))

    result = await push_to_provider(
        database_url=settings.database_url,
        planning_id=state["planning_id"],  # type: ignore[arg-type]
    )

    pushed_tasks = result.get("pushed_tasks", [])
    failed_tasks = result.get("failed_tasks", [])

    logger.info("Push complete: %d pushed, %d failed.", len(pushed_tasks), len(failed_tasks))

    return {
        **state,  # type: ignore[misc]
        "pushed_tasks": pushed_tasks,
        "failed_tasks": failed_tasks,
        "status": "push_complete" if not failed_tasks else "push_partial",
    }
