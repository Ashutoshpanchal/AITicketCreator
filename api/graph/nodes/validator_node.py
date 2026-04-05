"""Validator node - validates tasks for correctness."""

import logging
from typing import Any

from api.graph.state import ProjectState
from api.mcp_client import MCPClient

logger = logging.getLogger(__name__)


async def validator_node(state: ProjectState, mcp_client: MCPClient) -> ProjectState:
    """Call the validator agent to check tasks for correctness.

    Calls the run_validator_agent MCP tool and updates state with any
    validation errors found.

    Args:
        state: Current workflow state.
        mcp_client: MCP client for calling server tools.

    Returns:
        Updated workflow state with validation_errors list populated.
    """
    logger.info("Executing validator_node for planning_id=%s.", state.get("planning_id"))

    from api.config import get_settings

    settings = get_settings()
    result: dict[str, Any] = await mcp_client.call_tool(
        "run_validator_agent_tool",
        {
            "planning_id": state["planning_id"],
        },
    )

    validation_errors = result.get("validation_errors", [])
    logger.info("Validator found %d errors.", len(validation_errors))

    return {
        **state,  # type: ignore[misc]
        "validation_errors": validation_errors,
        "status": "validated" if not validation_errors else "validation_failed",
    }
