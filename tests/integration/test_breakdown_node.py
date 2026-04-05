"""Integration tests for breakdown node."""

from typing import Any
from unittest.mock import AsyncMock

import pytest

from api.graph.state import ProjectState


def _make_state(sample_plan_json: dict[str, Any]) -> ProjectState:
    """Build a ProjectState ready for the breakdown node."""
    return {
        "project_name": "Test Project",
        "brief_doc": "Sample brief",
        "planning_id": "00000000-0000-0000-0000-000000000001",
        "plan_json": sample_plan_json,
        "needs_clarification": False,
        "clarification_questions": [],
        "tasks": [],
        "net_new_tasks": [],
        "validation_errors": [],
        "pushed_tasks": [],
        "failed_tasks": [],
        "retry_count": 0,
        "status": "planned",
        "job_id": "00000000-0000-0000-0000-000000000099",
    }


@pytest.mark.asyncio
async def test_breakdown_node_sets_tasks(
    mock_mcp_client: AsyncMock,
    sample_plan_json: dict[str, Any],
    sample_tasks: list[dict[str, Any]],
) -> None:
    """breakdown_node should populate the tasks list from the MCP tool response."""
    mock_mcp_client.call_tool = AsyncMock(return_value={"tasks": sample_tasks})

    from api.graph.nodes.breakdown_node import breakdown_node

    state = _make_state(sample_plan_json)
    result = await breakdown_node(state, mock_mcp_client)

    assert result["tasks"] == sample_tasks
    assert result["status"] == "breakdown_complete"


@pytest.mark.asyncio
async def test_breakdown_node_calls_correct_tool(
    mock_mcp_client: AsyncMock,
    sample_plan_json: dict[str, Any],
) -> None:
    """breakdown_node should call run_breakdown_agent_tool on the MCP client."""
    mock_mcp_client.call_tool = AsyncMock(return_value={"tasks": []})

    from api.graph.nodes.breakdown_node import breakdown_node

    state = _make_state(sample_plan_json)
    await breakdown_node(state, mock_mcp_client)

    mock_mcp_client.call_tool.assert_called_once()
    tool_name = mock_mcp_client.call_tool.call_args[0][0]
    assert tool_name == "run_breakdown_agent_tool"


@pytest.mark.asyncio
async def test_breakdown_node_passes_plan_json(
    mock_mcp_client: AsyncMock,
    sample_plan_json: dict[str, Any],
) -> None:
    """breakdown_node should pass plan_json in the tool arguments."""
    mock_mcp_client.call_tool = AsyncMock(return_value={"tasks": []})

    from api.graph.nodes.breakdown_node import breakdown_node

    state = _make_state(sample_plan_json)
    await breakdown_node(state, mock_mcp_client)

    call_args = mock_mcp_client.call_tool.call_args
    arguments = call_args[0][1]
    assert "plan_json" in arguments
    assert arguments["plan_json"] == sample_plan_json
