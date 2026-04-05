"""Unit tests for push agent (ticket_tools push_to_provider)."""

import asyncio
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest


def _make_pending_tasks() -> list[Any]:
    """Create mock Task ORM objects for testing push logic."""
    tasks = []
    for task_type, task_id, summary in [
        ("Epic", "epic-1", "Epic Task"),
        ("Story", "story-1", "Story Task"),
        ("Task", "task-1", "Leaf Task"),
    ]:
        t = MagicMock()
        t.id = task_id
        t.type = task_type
        t.summary = summary
        t.description = ""
        t.priority = "High"
        t.story_points = 3
        t.sprint = None
        t.milestone = "MVP" if task_type == "Epic" else None
        t.labels = []
        t.parent_id = None if task_type == "Epic" else "parent-id"
        tasks.append(t)
    return tasks


@pytest.mark.asyncio
async def test_push_order_epic_before_story_before_task() -> None:
    """Epics must be pushed before Stories, Stories before Tasks."""
    push_order: list[str] = []

    async def mock_create_ticket(ticket: dict[str, Any]) -> dict[str, Any]:
        push_order.append(ticket["type"])
        return {"id": f"provider-{ticket['id']}"}

    mock_provider = AsyncMock()
    mock_provider.create_ticket = mock_create_ticket

    pending_tasks = _make_pending_tasks()

    with (
        patch("mcp_server.tools.ticket_tools._build_settings"),
        patch("mcp_server.tools.ticket_tools.get_provider", return_value=mock_provider),
        patch("mcp_server.tools.ticket_tools._get_async_session") as mock_sf,
        patch("mcp_server.tools.ticket_tools.asyncio.sleep", new=AsyncMock()),
    ):
        mock_session = AsyncMock()
        mock_session.__aenter__ = AsyncMock(return_value=mock_session)
        mock_session.__aexit__ = AsyncMock(return_value=False)
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = pending_tasks
        mock_session.execute = AsyncMock(return_value=mock_result)
        mock_session.commit = AsyncMock()
        mock_sf.return_value.return_value = mock_session

        from mcp_server.tools.ticket_tools import push_to_provider

        result = await push_to_provider(
            database_url="postgresql+asyncpg://test",
            settings_dict={"ticket_provider": "goodday"},
            planning_id="00000000-0000-0000-0000-000000000001",
        )

    assert push_order == ["Epic", "Story", "Task"], f"Wrong push order: {push_order}"


@pytest.mark.asyncio
async def test_single_failure_does_not_stop_push() -> None:
    """A single provider failure should be recorded but not abort the whole push."""
    call_count = 0

    async def mock_create_ticket(ticket: dict[str, Any]) -> dict[str, Any]:
        nonlocal call_count
        call_count += 1
        if ticket["type"] == "Story":
            raise RuntimeError("Provider error")
        return {"id": f"provider-{ticket['id']}"}

    mock_provider = AsyncMock()
    mock_provider.create_ticket = mock_create_ticket

    pending_tasks = _make_pending_tasks()

    with (
        patch("mcp_server.tools.ticket_tools._build_settings"),
        patch("mcp_server.tools.ticket_tools.get_provider", return_value=mock_provider),
        patch("mcp_server.tools.ticket_tools._get_async_session") as mock_sf,
        patch("mcp_server.tools.ticket_tools.asyncio.sleep", new=AsyncMock()),
    ):
        mock_session = AsyncMock()
        mock_session.__aenter__ = AsyncMock(return_value=mock_session)
        mock_session.__aexit__ = AsyncMock(return_value=False)
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = pending_tasks
        mock_session.execute = AsyncMock(return_value=mock_result)
        mock_session.commit = AsyncMock()
        mock_sf.return_value.return_value = mock_session

        from mcp_server.tools.ticket_tools import push_to_provider

        result = await push_to_provider(
            database_url="postgresql+asyncpg://test",
            settings_dict={"ticket_provider": "goodday"},
            planning_id="00000000-0000-0000-0000-000000000001",
        )

    # All 3 tasks should have been attempted
    assert call_count == 3
    assert len(result["pushed_tasks"]) == 2
    assert len(result["failed_tasks"]) == 1


@pytest.mark.asyncio
async def test_rate_limit_respected() -> None:
    """asyncio.sleep should be called once per task to enforce rate limiting."""
    mock_provider = AsyncMock()
    mock_provider.create_ticket = AsyncMock(return_value={"id": "provider-1"})

    pending_tasks = _make_pending_tasks()
    sleep_calls: list[float] = []

    async def mock_sleep(delay: float) -> None:
        sleep_calls.append(delay)

    with (
        patch("mcp_server.tools.ticket_tools._build_settings"),
        patch("mcp_server.tools.ticket_tools.get_provider", return_value=mock_provider),
        patch("mcp_server.tools.ticket_tools._get_async_session") as mock_sf,
        patch("mcp_server.tools.ticket_tools.asyncio.sleep", side_effect=mock_sleep),
    ):
        mock_session = AsyncMock()
        mock_session.__aenter__ = AsyncMock(return_value=mock_session)
        mock_session.__aexit__ = AsyncMock(return_value=False)
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = pending_tasks
        mock_session.execute = AsyncMock(return_value=mock_result)
        mock_session.commit = AsyncMock()
        mock_sf.return_value.return_value = mock_session

        from mcp_server.tools.ticket_tools import push_to_provider

        await push_to_provider(
            database_url="postgresql+asyncpg://test",
            settings_dict={"ticket_provider": "goodday"},
            planning_id="00000000-0000-0000-0000-000000000001",
        )

    # Should have slept once per task (3 tasks = 3 sleeps)
    assert len(sleep_calls) == len(pending_tasks)
    # Each sleep should be the rate limit delay (0.1s = 10 req/sec)
    for delay in sleep_calls:
        assert delay == pytest.approx(0.1)
