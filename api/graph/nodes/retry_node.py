"""Retry node - retries failed task pushes with backoff."""

import logging
from typing import Any

from api.graph.state import ProjectState
from api.mcp_client import MCPClient

logger = logging.getLogger(__name__)


async def retry_node(state: ProjectState, mcp_client: MCPClient) -> ProjectState:
    """Retry failed task pushes using exponential backoff.

    Calls the retry_failed_pushes_tool MCP tool. Increments retry_count
    and updates failed_tasks with any permanently failed entries.

    Args:
        state: Current workflow state.
        mcp_client: MCP client for calling server tools.

    Returns:
        Updated workflow state with failed_tasks updated and retry_count incremented.
    """
    logger.info(
        "Executing retry_node for planning_id=%s (retry_count=%d).",
        state.get("planning_id"),
        state.get("retry_count", 0),
    )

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
        "retry_failed_pushes_tool",
        {
            "settings_dict": settings_dict,
            "planning_id": state["planning_id"],
        },
    )

    still_failed = result.get("still_failed", [])
    retried = result.get("retried_tasks", [])
    current_retry_count = state.get("retry_count", 0)

    logger.info(
        "Retry complete: %d recovered, %d still failed.",
        len(retried),
        len(still_failed),
    )

    return {
        **state,  # type: ignore[misc]
        "failed_tasks": still_failed,
        "retry_count": current_retry_count + 1,
        "status": "retry_complete" if not still_failed else "retry_partial",
    }
