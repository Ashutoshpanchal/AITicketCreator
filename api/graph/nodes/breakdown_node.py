"""Breakdown node — breaks plan into Epic/Story/Task hierarchy."""

import logging

from api.agents.breakdown import run_breakdown_agent
from api.graph.state import ProjectState
from api.services.db import save_tasks

logger = logging.getLogger(__name__)


async def breakdown_node(state: ProjectState) -> ProjectState:
    """Decompose the plan into tasks and persist them to the database.

    Args:
        state: Current workflow state.

    Returns:
        Updated workflow state with tasks list populated.
    """
    from api.config import get_settings
    settings = get_settings()

    logger.info("Executing breakdown_node for planning_id=%s.", state.get("planning_id"))

    result = await run_breakdown_agent(
        planning_id=state["planning_id"],  # type: ignore[arg-type]
        plan_json=state["plan_json"],  # type: ignore[arg-type]
    )

    tasks = result.get("tasks", [])
    logger.info("Breakdown produced %d tasks.", len(tasks))

    if tasks:
        await save_tasks(settings.database_url, state["planning_id"], tasks)  # type: ignore[arg-type]

    return {
        **state,  # type: ignore[misc]
        "tasks": tasks,
        "status": "breakdown_complete",
    }
