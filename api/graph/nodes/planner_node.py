"""Planner node — analyzes brief and creates plan_json."""

import logging

from api.agents.planner import run_planner_agent
from api.graph.state import ProjectState
from api.services.db import check_duplicate, create_planning

logger = logging.getLogger(__name__)


async def planner_node(state: ProjectState) -> ProjectState:
    """Analyze the project brief and produce a structured plan.

    Checks for duplicate briefs first, then runs the planner agent.
    Sets needs_clarification=True when the brief is too vague.

    Args:
        state: Current workflow state.

    Returns:
        Updated workflow state with plan_json or clarification fields set.
    """
    from api.config import get_settings
    settings = get_settings()

    logger.info("Executing planner_node for project '%s'.", state.get("project_name"))

    # Check duplicate on first pass (planning_id not yet set)
    if not state.get("planning_id"):
        dup = await check_duplicate(settings.database_url, state["brief_doc"])
        if dup.get("exists"):
            logger.info("Duplicate brief — reusing planning_id=%s.", dup["planning_id"])
            return {
                **state,  # type: ignore[misc]
                "planning_id": dup["planning_id"],
                "status": "duplicate",
            }

        planning = await create_planning(
            settings.database_url, state["project_name"], state["brief_doc"]
        )
        state = {**state, "planning_id": planning["id"]}  # type: ignore[misc]

    result = await run_planner_agent(state["brief_doc"])

    if result.get("needs_clarification"):
        logger.info("Planner requests clarification.")
        return {
            **state,  # type: ignore[misc]
            "plan_json": None,
            "needs_clarification": True,
            "clarification_questions": result.get("clarification_questions", []),
            "status": "needs_clarification",
        }

    logger.info("Planner produced plan_json successfully.")
    return {
        **state,  # type: ignore[misc]
        "plan_json": result,
        "needs_clarification": False,
        "clarification_questions": [],
        "status": "planned",
    }
