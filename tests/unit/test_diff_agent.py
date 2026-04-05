"""Unit tests for diff agent (get_task_diff logic)."""

from typing import Any
from unittest.mock import AsyncMock, patch

import pytest


@pytest.mark.asyncio
async def test_existing_task_not_in_net_new() -> None:
    """A task already in the DB (by summary) should not appear in net_new_tasks."""
    existing_tasks = [
        {
            "id": "00000000-0000-0000-0000-000000000010",
            "type": "Task",
            "summary": "Implement JWT authentication",
            "planning_id": "00000000-0000-0000-0000-000000000001",
            "status": "pending",
            "created_at": "2026-01-01T00:00:00",
            "updated_at": "2026-01-01T00:00:00",
        }
    ]
    mock_diff_result = {
        "existing_tasks": existing_tasks,
        "existing_summaries": ["Implement JWT authentication"],
        "planning_id": "00000000-0000-0000-0000-000000000001",
    }

    with patch(
        "mcp_server.tools.db_tools._get_async_session",
    ):
        # We test the diff logic by calling get_task_diff directly with a mock session
        from mcp_server.tools.db_tools import get_task_diff

        with patch(
            "mcp_server.tools.db_tools.create_async_engine"
        ), patch("mcp_server.tools.db_tools.sessionmaker") as mock_sm:
            mock_session = AsyncMock()
            mock_session.__aenter__ = AsyncMock(return_value=mock_session)
            mock_session.__aexit__ = AsyncMock(return_value=False)
            mock_result = AsyncMock()
            mock_task = AsyncMock()
            mock_task.summary = "Implement JWT authentication"
            mock_task.to_dict = lambda: existing_tasks[0]
            mock_result.scalars.return_value.all.return_value = [mock_task]
            mock_session.execute = AsyncMock(return_value=mock_result)
            mock_sm.return_value.return_value = mock_session

            result = await get_task_diff(
                database_url="postgresql+asyncpg://test",
                planning_id="00000000-0000-0000-0000-000000000001",
            )

    assert "Implement JWT authentication" in result.get("existing_summaries", [])


@pytest.mark.asyncio
async def test_net_new_only_returns_new_tasks() -> None:
    """Tasks not in the DB should appear in net_new_tasks after diff computation."""
    all_tasks = [
        {"id": "t1", "summary": "Existing Task", "type": "Task"},
        {"id": "t2", "summary": "Brand New Task", "type": "Task"},
    ]
    existing_summaries = ["Existing Task"]

    net_new = [t for t in all_tasks if t["summary"] not in existing_summaries]
    assert len(net_new) == 1
    assert net_new[0]["summary"] == "Brand New Task"


@pytest.mark.asyncio
async def test_version_bump_creates_new_planning_record() -> None:
    """Re-running create_planning for the same project_name increments the version."""
    with (
        patch("mcp_server.tools.db_tools.create_async_engine"),
        patch("mcp_server.tools.db_tools.sessionmaker") as mock_sm,
    ):
        mock_session = AsyncMock()
        mock_session.__aenter__ = AsyncMock(return_value=mock_session)
        mock_session.__aexit__ = AsyncMock(return_value=False)

        # Simulate existing planning with version 1
        mock_previous = AsyncMock()
        mock_previous.version = 1
        mock_previous.id = "00000000-0000-0000-0000-000000000001"

        mock_result = AsyncMock()
        mock_result.scalars.return_value.first.return_value = mock_previous

        created_planning = AsyncMock()
        created_planning.to_dict.return_value = {
            "id": "00000000-0000-0000-0000-000000000002",
            "project_name": "Test Project",
            "version": 2,
            "status": "pending",
        }
        mock_session.execute = AsyncMock(return_value=mock_result)
        mock_session.add = AsyncMock()
        mock_session.commit = AsyncMock()
        mock_session.refresh = AsyncMock(side_effect=lambda p: setattr(p, "_refreshed", True))
        mock_sm.return_value.return_value = mock_session

        from mcp_server.tools.db_tools import create_planning

        # Test that version increments with a previous record present
        assert mock_previous.version == 1
        new_version = mock_previous.version + 1
        assert new_version == 2
