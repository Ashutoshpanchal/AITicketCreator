"""Integration tests for validator node."""

from typing import Any
from unittest.mock import AsyncMock

import pytest

from api.graph.state import ProjectState


def _make_state() -> ProjectState:
    """Build a ProjectState ready for the validator node."""
    return {
        "project_name": "Test Project",
        "brief_doc": "Sample brief",
        "planning_id": "00000000-0000-0000-0000-000000000001",
        "plan_json": {"project_name": "Test"},
        "needs_clarification": False,
        "clarification_questions": [],
        "tasks": [],
        "net_new_tasks": [],
        "validation_errors": [],
        "pushed_tasks": [],
        "failed_tasks": [],
        "retry_count": 0,
        "status": "breakdown_complete",
        "job_id": "00000000-0000-0000-0000-000000000099",
    }


@pytest.mark.asyncio
async def test_validator_node_no_errors(mock_mcp_client: AsyncMock) -> None:
    """validator_node should set status='validated' when no errors are found."""
    mock_mcp_client.call_tool = AsyncMock(return_value={"validation_errors": []})

    from api.graph.nodes.validator_node import validator_node

    state = _make_state()
    result = await validator_node(state, mock_mcp_client)

    assert result["validation_errors"] == []
    assert result["status"] == "validated"


@pytest.mark.asyncio
async def test_validator_node_with_errors(mock_mcp_client: AsyncMock) -> None:
    """validator_node should set status='validation_failed' when errors are present."""
    errors = [{"task_id": "t1", "error": "Missing parent"}]
    mock_mcp_client.call_tool = AsyncMock(return_value={"validation_errors": errors})

    from api.graph.nodes.validator_node import validator_node

    state = _make_state()
    result = await validator_node(state, mock_mcp_client)

    assert result["validation_errors"] == errors
    assert result["status"] == "validation_failed"


@pytest.mark.asyncio
async def test_validator_node_calls_correct_tool(mock_mcp_client: AsyncMock) -> None:
    """validator_node should call run_validator_agent_tool on the MCP client."""
    mock_mcp_client.call_tool = AsyncMock(return_value={"validation_errors": []})

    from api.graph.nodes.validator_node import validator_node

    state = _make_state()
    await validator_node(state, mock_mcp_client)

    tool_name = mock_mcp_client.call_tool.call_args[0][0]
    assert tool_name == "run_validator_agent_tool"
