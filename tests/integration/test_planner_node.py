"""Integration tests for planner node."""

from typing import Any
from unittest.mock import AsyncMock

import pytest

from api.graph.state import ProjectState


def _make_state(brief_doc: str = "") -> ProjectState:
    """Build a minimal ProjectState for testing."""
    return {
        "project_name": "Test Project",
        "brief_doc": brief_doc or (
            "Build a modern e-commerce platform with user authentication, product catalog, "
            "shopping cart, payment processing, order management, and admin dashboard."
        ),
        "planning_id": None,
        "plan_json": None,
        "needs_clarification": False,
        "clarification_questions": [],
        "tasks": [],
        "net_new_tasks": [],
        "validation_errors": [],
        "pushed_tasks": [],
        "failed_tasks": [],
        "retry_count": 0,
        "status": "started",
        "job_id": "00000000-0000-0000-0000-000000000099",
    }


@pytest.mark.asyncio
async def test_planner_node_sets_plan_json(
    mock_mcp_client: AsyncMock,
    sample_plan_json: dict[str, Any],
) -> None:
    """planner_node should populate plan_json when the brief is sufficient."""
    mock_mcp_client.call_tool = AsyncMock(return_value=sample_plan_json)

    from api.graph.nodes.planner_node import planner_node

    state = _make_state()
    result = await planner_node(state, mock_mcp_client)

    assert result["plan_json"] == sample_plan_json
    assert result["needs_clarification"] is False
    assert result["status"] == "planned"


@pytest.mark.asyncio
async def test_planner_node_sets_needs_clarification(
    mock_mcp_client: AsyncMock,
) -> None:
    """planner_node should set needs_clarification=True for a vague brief."""
    clarification_response = {
        "needs_clarification": True,
        "clarification_questions": ["What features?", "Target audience?"],
    }
    mock_mcp_client.call_tool = AsyncMock(return_value=clarification_response)

    from api.graph.nodes.planner_node import planner_node

    state = _make_state(brief_doc="Build a website")
    result = await planner_node(state, mock_mcp_client)

    assert result["needs_clarification"] is True
    assert len(result["clarification_questions"]) == 2
    assert result["status"] == "needs_clarification"


@pytest.mark.asyncio
async def test_planner_node_calls_correct_tool(mock_mcp_client: AsyncMock) -> None:
    """planner_node should call run_planner_agent_tool on the MCP client."""
    mock_mcp_client.call_tool = AsyncMock(return_value={"project_name": "Test"})

    from api.graph.nodes.planner_node import planner_node

    state = _make_state()
    await planner_node(state, mock_mcp_client)

    mock_mcp_client.call_tool.assert_called_once()
    call_args = mock_mcp_client.call_tool.call_args
    assert call_args[0][0] == "run_planner_agent_tool"
