"""Integration tests for retry node."""

from typing import Any
from unittest.mock import AsyncMock

import pytest

from api.graph.state import ProjectState


def _make_state(retry_count: int = 0, failed_tasks: list | None = None) -> ProjectState:
    """Build a ProjectState ready for the retry node."""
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
        "pushed_tasks": [{"id": "t1", "goodday_id": "gd-100"}],
        "failed_tasks": failed_tasks or [{"id": "t2", "error": "Timeout"}],
        "retry_count": retry_count,
        "status": "push_partial",
        "job_id": "00000000-0000-0000-0000-000000000099",
    }


@pytest.mark.asyncio
async def test_retry_node_increments_retry_count(mock_mcp_client: AsyncMock) -> None:
    """retry_node should increment retry_count by 1."""
    mock_mcp_client.call_tool = AsyncMock(return_value={
        "retried_tasks": [{"id": "t2", "goodday_id": "gd-200"}],
        "still_failed": [],
    })

    from api.graph.nodes.retry_node import retry_node

    state = _make_state(retry_count=1)
    result = await retry_node(state, mock_mcp_client)

    assert result["retry_count"] == 2


@pytest.mark.asyncio
async def test_retry_node_clears_failed_on_success(mock_mcp_client: AsyncMock) -> None:
    """retry_node should clear failed_tasks when all retries succeed."""
    mock_mcp_client.call_tool = AsyncMock(return_value={
        "retried_tasks": [{"id": "t2", "goodday_id": "gd-200"}],
        "still_failed": [],
    })

    from api.graph.nodes.retry_node import retry_node

    state = _make_state(retry_count=0)
    result = await retry_node(state, mock_mcp_client)

    assert result["failed_tasks"] == []
    assert result["status"] == "retry_complete"


@pytest.mark.asyncio
async def test_retry_node_keeps_still_failed(mock_mcp_client: AsyncMock) -> None:
    """retry_node should preserve still_failed tasks in state."""
    still_failed = [{"id": "t2", "error": "Permanent failure"}]
    mock_mcp_client.call_tool = AsyncMock(return_value={
        "retried_tasks": [],
        "still_failed": still_failed,
    })

    from api.graph.nodes.retry_node import retry_node

    state = _make_state(retry_count=2)
    result = await retry_node(state, mock_mcp_client)

    assert result["failed_tasks"] == still_failed
    assert result["status"] == "retry_partial"


@pytest.mark.asyncio
async def test_retry_node_calls_correct_tool(mock_mcp_client: AsyncMock) -> None:
    """retry_node should call retry_failed_pushes_tool on the MCP client."""
    mock_mcp_client.call_tool = AsyncMock(return_value={"retried_tasks": [], "still_failed": []})

    from api.graph.nodes.retry_node import retry_node

    state = _make_state()
    await retry_node(state, mock_mcp_client)

    tool_name = mock_mcp_client.call_tool.call_args[0][0]
    assert tool_name == "retry_failed_pushes_tool"
