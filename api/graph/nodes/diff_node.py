"""Diff node - finds net new tasks not yet in DB."""

import logging
from typing import Any

from api.graph.state import ProjectState
from api.mcp_client import MCPClient

logger = logging.getLogger(__name__)


async def diff_node(state: ProjectState, mcp_client: MCPClient) -> ProjectState:
    """Compute net new tasks by comparing planned tasks against existing DB records.

    Calls the tool_get_task_diff MCP tool to fetch existing task summaries,
    then filters the current tasks list to only include those not already stored.

    Args:
        state: Current workflow state.
        mcp_client: MCP client for calling server tools.

    Returns:
        Updated workflow state with net_new_tasks list populated.
    """
    logger.info("Executing diff_node for planning_id=%s.", state.get("planning_id"))

    result: dict[str, Any] = await mcp_client.call_tool(
        "tool_get_task_diff",
        {"planning_id": state["planning_id"]},
    )

    existing_summaries: set[str] = set(result.get("existing_summaries", []))
    all_tasks: list[dict[str, Any]] = state.get("tasks") or []

    net_new_tasks = [
        t for t in all_tasks
        if t.get("summary") not in existing_summaries
    ]

    logger.info(
        "Diff: %d total tasks, %d existing, %d net new.",
        len(all_tasks),
        len(existing_summaries),
        len(net_new_tasks),
    )

    return {
        **state,  # type: ignore[misc]
        "net_new_tasks": net_new_tasks,
        "status": "diff_complete",
    }
