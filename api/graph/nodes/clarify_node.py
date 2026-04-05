"""Clarify node - enriches brief with clarification answers."""

import logging
from typing import Any

from api.graph.state import ProjectState
from api.mcp_client import MCPClient

logger = logging.getLogger(__name__)


async def clarify_node(state: ProjectState, mcp_client: MCPClient) -> ProjectState:
    """Enrich the project brief by answering clarification questions.

    Calls the run_clarify_agent_tool MCP tool with the current brief and
    clarification questions. Updates state with the enriched brief and resets
    needs_clarification to False so the planner can re-run.

    Args:
        state: Current workflow state.
        mcp_client: MCP client for calling server tools.

    Returns:
        Updated workflow state with enriched brief_doc and needs_clarification=False.
    """
    logger.info(
        "Executing clarify_node for project '%s'.", state.get("project_name")
    )

    from api.config import get_settings

    settings = get_settings()
    result: dict[str, Any] = await mcp_client.call_tool(
        "run_clarify_agent_tool",
        {
            "brief_doc": state["brief_doc"],
            "clarification_questions": state.get("clarification_questions") or [],
        },
    )

    enriched_brief = result.get("enriched_brief", state["brief_doc"])
    confidence = result.get("confidence", "low")
    logger.info(
        "Clarify complete. Confidence=%s, brief length=%d -> %d.",
        confidence,
        len(state["brief_doc"]),
        len(enriched_brief),
    )

    return {
        **state,  # type: ignore[misc]
        "brief_doc": enriched_brief,
        "needs_clarification": False,
        "clarification_questions": [],
        "status": "clarified",
    }
