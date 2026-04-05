"""Unit tests for validator agent."""

from typing import Any
from unittest.mock import AsyncMock, patch

import pytest


@pytest.mark.asyncio
async def test_missing_parent_flagged(mock_model_router: AsyncMock) -> None:
    """A Task whose parent_id does not match any existing task ID should be flagged."""
    tasks = [
        {
            "id": "epic-1",
            "type": "Epic",
            "summary": "Epic One",
            "milestone": "MVP",
            "parent_id": None,
            "story_points": 8,
            "planning_id": "00000000-0000-0000-0000-000000000001",
            "status": "pending",
            "created_at": "2026-01-01T00:00:00",
            "updated_at": "2026-01-01T00:00:00",
        },
        {
            "id": "task-1",
            "type": "Task",
            "summary": "Orphan Task",
            "parent_id": "non-existent-story",
            "story_points": 3,
            "planning_id": "00000000-0000-0000-0000-000000000001",
            "status": "pending",
            "created_at": "2026-01-01T00:00:00",
            "updated_at": "2026-01-01T00:00:00",
        },
    ]

    mock_diff = {"existing_tasks": tasks, "existing_summaries": [t["summary"] for t in tasks]}
    mock_validation = {
        "validation_errors": [{"task_id": "task-1", "error": "Missing parent reference"}]
    }

    mock_model_router.chat_json = AsyncMock(return_value=mock_validation)

    with patch("mcp_server.tools.agent_tools.get_task_diff", new=AsyncMock(return_value=mock_diff)):
        from mcp_server.tools.agent_tools import run_validator_agent

        result = await run_validator_agent(
            database_url="postgresql+asyncpg://test",
            model_router=mock_model_router,
            planning_id="00000000-0000-0000-0000-000000000001",
        )

    errors = result.get("validation_errors", [])
    assert any("parent" in e.get("error", "").lower() for e in errors), (
        "Expected a missing-parent validation error"
    )


@pytest.mark.asyncio
async def test_empty_summary_flagged(mock_model_router: AsyncMock) -> None:
    """A task with an empty summary should produce a validation error."""
    tasks = [
        {
            "id": "task-1",
            "type": "Task",
            "summary": "",
            "parent_id": "story-1",
            "story_points": 3,
            "planning_id": "00000000-0000-0000-0000-000000000001",
            "status": "pending",
            "created_at": "2026-01-01T00:00:00",
            "updated_at": "2026-01-01T00:00:00",
        }
    ]

    mock_diff = {"existing_tasks": tasks, "existing_summaries": []}
    mock_validation = {
        "validation_errors": [{"task_id": "task-1", "error": "Empty summary field"}]
    }

    mock_model_router.chat_json = AsyncMock(return_value=mock_validation)

    with patch("mcp_server.tools.agent_tools.get_task_diff", new=AsyncMock(return_value=mock_diff)):
        from mcp_server.tools.agent_tools import run_validator_agent

        result = await run_validator_agent(
            database_url="postgresql+asyncpg://test",
            model_router=mock_model_router,
            planning_id="00000000-0000-0000-0000-000000000001",
        )

    errors = result.get("validation_errors", [])
    assert len(errors) > 0, "Expected validation error for empty summary"


@pytest.mark.asyncio
async def test_invalid_story_points_flagged(mock_model_router: AsyncMock) -> None:
    """Story points outside [1,3,5,8,13] should produce a validation error."""
    tasks = [
        {
            "id": "story-1",
            "type": "Story",
            "summary": "Story with bad points",
            "parent_id": "epic-1",
            "story_points": 7,
            "planning_id": "00000000-0000-0000-0000-000000000001",
            "status": "pending",
            "created_at": "2026-01-01T00:00:00",
            "updated_at": "2026-01-01T00:00:00",
        }
    ]

    mock_diff = {"existing_tasks": tasks, "existing_summaries": [t["summary"] for t in tasks]}
    mock_validation = {
        "validation_errors": [
            {"task_id": "story-1", "error": "story_points 7 not in [1,3,5,8,13]"}
        ]
    }

    mock_model_router.chat_json = AsyncMock(return_value=mock_validation)

    with patch("mcp_server.tools.agent_tools.get_task_diff", new=AsyncMock(return_value=mock_diff)):
        from mcp_server.tools.agent_tools import run_validator_agent

        result = await run_validator_agent(
            database_url="postgresql+asyncpg://test",
            model_router=mock_model_router,
            planning_id="00000000-0000-0000-0000-000000000001",
        )

    errors = result.get("validation_errors", [])
    assert any("story_points" in e.get("error", "").lower() for e in errors), (
        "Expected story_points validation error"
    )


@pytest.mark.asyncio
async def test_circular_blocked_by_flagged(mock_model_router: AsyncMock) -> None:
    """Circular blocked_by references should produce a validation error."""
    tasks = [
        {
            "id": "task-1",
            "type": "Task",
            "summary": "Task A",
            "parent_id": "story-1",
            "story_points": 3,
            "blocked_by": ["task-2"],
            "planning_id": "00000000-0000-0000-0000-000000000001",
            "status": "pending",
            "created_at": "2026-01-01T00:00:00",
            "updated_at": "2026-01-01T00:00:00",
        },
        {
            "id": "task-2",
            "type": "Task",
            "summary": "Task B",
            "parent_id": "story-1",
            "story_points": 3,
            "blocked_by": ["task-1"],
            "planning_id": "00000000-0000-0000-0000-000000000001",
            "status": "pending",
            "created_at": "2026-01-01T00:00:00",
            "updated_at": "2026-01-01T00:00:00",
        },
    ]

    mock_diff = {"existing_tasks": tasks, "existing_summaries": [t["summary"] for t in tasks]}
    mock_validation = {
        "validation_errors": [
            {"task_id": "task-1", "error": "Circular blocked_by dependency detected"}
        ]
    }

    mock_model_router.chat_json = AsyncMock(return_value=mock_validation)

    with patch("mcp_server.tools.agent_tools.get_task_diff", new=AsyncMock(return_value=mock_diff)):
        from mcp_server.tools.agent_tools import run_validator_agent

        result = await run_validator_agent(
            database_url="postgresql+asyncpg://test",
            model_router=mock_model_router,
            planning_id="00000000-0000-0000-0000-000000000001",
        )

    errors = result.get("validation_errors", [])
    assert any("circular" in e.get("error", "").lower() for e in errors), (
        "Expected circular dependency validation error"
    )
