"""Integration tests for diff node."""

from typing import Any
from unittest.mock import AsyncMock

import pytest

from api.graph.state import ProjectState


def _make_state(tasks: list[dict[str, Any]] | None = None) -> ProjectState:
    """Build a ProjectState ready for the diff node."""
    return {
        "project_name": "Test Project",
        "brief_doc": "Sample brief",
        "planning_id": "00000000-0000-0000-0000-000000000001",
        "plan_json": {"project_name": "Test"},
        "needs_clarification": False,
        "clarification_questions": [],
        "tasks": tasks or [
            {"id": "t1", "summary": "New Task", "type": "Task"},
            {"id": "t2", "summary": "Existing Task", "type": "Task"},
        ],
        "net_new_tasks": [],
        "validation_errors": [],
        "pushed_tasks": [],
        "failed_tasks": [],
        "retry_count": 0,
        "status": "validated",
        "job_id": "00000000-0000-0000-0000-000000000099",
    }


@pytest.mark.asyncio
async def test_diff_node_filters_existing_tasks(mock_mcp_client: AsyncMock) -> None:
    """diff_node should exclude tasks whose summaries already exist in the DB."""
    mock_mcp_client.call_tool = AsyncMock(return_value={
        "existing_summaries": ["Existing Task"],
        "existing_tasks": [{"id": "db-1", "summary": "Existing Task"}],
        "planning_id": "00000000-0000-0000-0000-000000000001",
    })

    from api.graph.nodes.diff_node import diff_node

    state = _make_state()
    result = await diff_node(state, mock_mcp_client)

    net_new = result["net_new_tasks"]
    assert len(net_new) == 1
    assert net_new[0]["summary"] == "New Task"


@pytest.mark.asyncio
async def test_diff_node_all_new_when_no_existing(mock_mcp_client: AsyncMock) -> None:
    """diff_node should return all tasks as net_new when DB is empty."""
    mock_mcp_client.call_tool = AsyncMock(return_value={
        "existing_summaries": [],
        "existing_tasks": [],
        "planning_id": "00000000-0000-0000-0000-000000000001",
    })

    tasks = [
        {"id": "t1", "summary": "Task One", "type": "Task"},
        {"id": "t2", "summary": "Task Two", "type": "Task"},
    ]

    from api.graph.nodes.diff_node import diff_node

    state = _make_state(tasks=tasks)
    result = await diff_node(state, mock_mcp_client)

    assert len(result["net_new_tasks"]) == 2


@pytest.mark.asyncio
async def test_diff_node_empty_when_all_existing(mock_mcp_client: AsyncMock) -> None:
    """diff_node should return empty net_new_tasks when all tasks already exist."""
    tasks = [
        {"id": "t1", "summary": "Task One", "type": "Task"},
    ]
    mock_mcp_client.call_tool = AsyncMock(return_value={
        "existing_summaries": ["Task One"],
        "existing_tasks": tasks,
        "planning_id": "00000000-0000-0000-0000-000000000001",
    })

    from api.graph.nodes.diff_node import diff_node

    state = _make_state(tasks=tasks)
    result = await diff_node(state, mock_mcp_client)

    assert result["net_new_tasks"] == []
