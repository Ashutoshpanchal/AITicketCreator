"""Planner node - analyzes brief and creates plan_json."""

import logging
from typing import Any

from api.graph.state import ProjectState
from api.mcp_client import MCPClient

logger = logging.getLogger(__name__)


async def planner_node(state: ProjectState, mcp_client: MCPClient) -> ProjectState:
    """Call the planner agent to analyze the brief and produce a plan.

    Calls the run_planner_agent MCP tool. If the brief is too short, sets
    needs_clarification=True and populates clarification_questions. Otherwise
    populates plan_json.

    Args:
        state: Current workflow state.
        mcp_client: MCP client for calling server tools.

    Returns:
        Updated workflow state with plan_json or clarification fields set.
    """
    logger.info("Executing planner_node for project '%s'.", state.get("project_name"))

    from api.config import get_settings

    settings = get_settings()
    result: dict[str, Any] = await mcp_client.call_tool(
        "run_planner_agent_tool",
        {
            "brief_doc": state["brief_doc"],
        },
    )

    updated: ProjectState = {
        **state,  # type: ignore[misc]
        "plan_json": None,
        "needs_clarification": False,
        "clarification_questions": [],
    }

    if result.get("needs_clarification"):
        updated["needs_clarification"] = True
        updated["clarification_questions"] = result.get("clarification_questions", [])
        updated["status"] = "needs_clarification"
        logger.info("Planner requests clarification.")
    else:
        updated["plan_json"] = result
        updated["needs_clarification"] = False
        updated["status"] = "planned"
        logger.info("Planner produced plan_json successfully.")

    return updated
