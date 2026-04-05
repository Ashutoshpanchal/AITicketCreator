"""Integration tests for push node."""

from typing import Any
from unittest.mock import AsyncMock

import pytest

from api.graph.state import ProjectState


def _make_state() -> ProjectState:
    """Build a ProjectState ready for the push node."""
    return {
        "project_name": "Test Project",
        "brief_doc": "Sample brief",
        "planning_id": "00000000-0000-0000-0000-000000000001",
        "plan_json": {"project_name": "Test"},
        "needs_clarification": False,
        "clarification_questions": [],
        "tasks": [],
        "net_new_tasks": [
            {"id": "t1", "summary": "New Task", "type": "Task"},
        ],
        "validation_errors": [],
        "pushed_tasks": [],
        "failed_tasks": [],
        "retry_count": 0,
        "status": "diff_complete",
        "job_id": "00000000-0000-0000-0000-000000000099",
    }


@pytest.mark.asyncio
async def test_push_node_sets_pushed_tasks(mock_mcp_client: AsyncMock) -> None:
    """push_node should populate pushed_tasks from the MCP tool response."""
    pushed = [{"id": "t1", "goodday_id": "gd-100"}]
    mock_mcp_client.call_tool = AsyncMock(return_value={
        "pushed_tasks": pushed,
        "failed_tasks": [],
    })

    from api.graph.nodes.push_node import push_node

    state = _make_state()
    result = await push_node(state, mock_mcp_client)

    assert result["pushed_tasks"] == pushed
    assert result["failed_tasks"] == []
    assert result["status"] == "push_complete"


@pytest.mark.asyncio
async def test_push_node_sets_partial_status_on_failures(mock_mcp_client: AsyncMock) -> None:
    """push_node should set status='push_partial' when some tasks fail."""
    mock_mcp_client.call_tool = AsyncMock(return_value={
        "pushed_tasks": [{"id": "t1"}],
        "failed_tasks": [{"id": "t2", "error": "Provider error"}],
    })

    from api.graph.nodes.push_node import push_node

    state = _make_state()
    result = await push_node(state, mock_mcp_client)

    assert result["status"] == "push_partial"
    assert len(result["failed_tasks"]) == 1


@pytest.mark.asyncio
async def test_push_node_calls_correct_tool(mock_mcp_client: AsyncMock) -> None:
    """push_node should call push_to_provider_tool on the MCP client."""
    mock_mcp_client.call_tool = AsyncMock(return_value={"pushed_tasks": [], "failed_tasks": []})

    from api.graph.nodes.push_node import push_node

    state = _make_state()
    await push_node(state, mock_mcp_client)

    tool_name = mock_mcp_client.call_tool.call_args[0][0]
    assert tool_name == "push_to_provider_tool"
