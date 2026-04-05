"""Breakdown node - breaks plan into Epic/Story/Task hierarchy."""

import logging
from typing import Any

from api.graph.state import ProjectState
from api.mcp_client import MCPClient

logger = logging.getLogger(__name__)


async def breakdown_node(state: ProjectState, mcp_client: MCPClient) -> ProjectState:
    """Call the breakdown agent to decompose the plan into tasks.

    Calls the run_breakdown_agent MCP tool and updates state with the
    resulting task list.

    Args:
        state: Current workflow state.
        mcp_client: MCP client for calling server tools.

    Returns:
        Updated workflow state with tasks list populated.
    """
    logger.info("Executing breakdown_node for planning_id=%s.", state.get("planning_id"))

    from api.config import get_settings

    settings = get_settings()
    result: dict[str, Any] = await mcp_client.call_tool(
        "run_breakdown_agent_tool",
        {
            "planning_id": state["planning_id"],
            "plan_json": state["plan_json"],
        },
    )

    tasks = result.get("tasks", [])
    logger.info("Breakdown produced %d tasks.", len(tasks))

    return {
        **state,  # type: ignore[misc]
        "tasks": tasks,
        "status": "breakdown_complete",
    }
