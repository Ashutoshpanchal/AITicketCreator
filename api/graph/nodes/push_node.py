"""Push node - pushes net new tasks to ticket provider."""

import logging
from typing import Any

from api.graph.state import ProjectState
from api.mcp_client import MCPClient

logger = logging.getLogger(__name__)


async def push_node(state: ProjectState, mcp_client: MCPClient) -> ProjectState:
    """Push net new tasks to the configured ticket provider.

    Calls the push_to_provider_tool MCP tool with the current planning_id.
    Updates state with pushed_tasks and failed_tasks.

    Args:
        state: Current workflow state.
        mcp_client: MCP client for calling server tools.

    Returns:
        Updated workflow state with pushed_tasks and failed_tasks populated.
    """
    logger.info("Executing push_node for planning_id=%s.", state.get("planning_id"))

    from api.config import get_settings

    settings = get_settings()
    settings_dict = {
        "ticket_provider": settings.ticket_provider,
        "goodday_api_key": settings.goodday_api_key,
        "goodday_project_id": settings.goodday_project_id,
        "jira_api_key": settings.jira_api_key,
        "jira_base_url": settings.jira_base_url,
        "jira_project_key": settings.jira_project_key,
        "linear_api_key": settings.linear_api_key,
        "linear_team_id": settings.linear_team_id,
    }

    result: dict[str, Any] = await mcp_client.call_tool(
        "push_to_provider_tool",
        {
            "settings_dict": settings_dict,
            "planning_id": state["planning_id"],
        },
    )

    pushed_tasks = result.get("pushed_tasks", [])
    failed_tasks = result.get("failed_tasks", [])

    logger.info(
        "Push complete: %d pushed, %d failed.", len(pushed_tasks), len(failed_tasks)
    )

    return {
        **state,  # type: ignore[misc]
        "pushed_tasks": pushed_tasks,
        "failed_tasks": failed_tasks,
        "status": "push_complete" if not failed_tasks else "push_partial",
    }
