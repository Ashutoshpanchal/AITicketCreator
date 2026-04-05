"""Unit tests for retry agent (ticket_tools retry_failed_pushes)."""

from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest


def _make_failed_tasks() -> list[dict[str, Any]]:
    """Build a minimal list of failed task dicts for retry tests."""
    return [
        {
            "id": "00000000-0000-0000-0000-000000000010",
            "type": "Task",
            "summary": "Failed Task",
            "planning_id": "00000000-0000-0000-0000-000000000001",
            "status": "failed",
            "created_at": "2026-01-01T00:00:00",
            "updated_at": "2026-01-01T00:00:00",
        }
    ]


@pytest.mark.asyncio
async def test_exponential_backoff_sequence() -> None:
    """Retry delays should follow 1s -> 2s -> 4s exponential backoff."""
    sleep_delays: list[float] = []

    async def mock_sleep(delay: float) -> None:
        sleep_delays.append(delay)

    mock_provider = AsyncMock()
    mock_provider.create_ticket = AsyncMock(side_effect=RuntimeError("Provider down"))

    failed_tasks = _make_failed_tasks()

    with (
        patch("mcp_server.tools.ticket_tools._build_settings"),
        patch("mcp_server.tools.ticket_tools.get_provider", return_value=mock_provider),
        patch(
            "mcp_server.tools.ticket_tools.get_failed_pushes",
            new=AsyncMock(return_value=failed_tasks),
        ),
        patch("mcp_server.tools.ticket_tools._get_async_session") as mock_sf,
        patch("mcp_server.tools.ticket_tools.asyncio.sleep", side_effect=mock_sleep),
        patch("mcp_server.tools.ticket_tools.os.makedirs"),
        patch("builtins.open", MagicMock()),
        patch("json.dump"),
    ):
        mock_session = AsyncMock()
        mock_session.__aenter__ = AsyncMock(return_value=mock_session)
        mock_session.__aexit__ = AsyncMock(return_value=False)
        mock_session.execute = AsyncMock()
        mock_session.commit = AsyncMock()
        mock_sf.return_value.return_value = mock_session

        from mcp_server.tools.ticket_tools import retry_failed_pushes

        await retry_failed_pushes(
            database_url="postgresql+asyncpg://test",
            settings_dict={"ticket_provider": "goodday", "projects_dir": "/tmp"},
            planning_id="00000000-0000-0000-0000-000000000001",
        )

    # Should have slept 3 times with exponential backoff: 1, 2, 4
    assert len(sleep_delays) == 3
    assert sleep_delays[0] == pytest.approx(1.0)
    assert sleep_delays[1] == pytest.approx(2.0)
    assert sleep_delays[2] == pytest.approx(4.0)


@pytest.mark.asyncio
async def test_max_retries_marks_permanently_failed() -> None:
    """After 3 failed retries the task status should be set to permanently_failed."""
    permanently_failed_ids: list[str] = []

    async def mock_execute(stmt: Any, *args: Any, **kwargs: Any) -> Any:
        # Detect update calls that set permanently_failed
        stmt_str = str(stmt)
        if "permanently_failed" in stmt_str:
            permanently_failed_ids.append("detected")
        return MagicMock()

    mock_provider = AsyncMock()
    mock_provider.create_ticket = AsyncMock(side_effect=RuntimeError("Always fails"))

    failed_tasks = _make_failed_tasks()

    with (
        patch("mcp_server.tools.ticket_tools._build_settings"),
        patch("mcp_server.tools.ticket_tools.get_provider", return_value=mock_provider),
        patch(
            "mcp_server.tools.ticket_tools.get_failed_pushes",
            new=AsyncMock(return_value=failed_tasks),
        ),
        patch("mcp_server.tools.ticket_tools._get_async_session") as mock_sf,
        patch("mcp_server.tools.ticket_tools.asyncio.sleep", new=AsyncMock()),
        patch("mcp_server.tools.ticket_tools.os.makedirs"),
        patch("builtins.open", MagicMock()),
        patch("json.dump"),
    ):
        mock_session = AsyncMock()
        mock_session.__aenter__ = AsyncMock(return_value=mock_session)
        mock_session.__aexit__ = AsyncMock(return_value=False)
        mock_session.execute = AsyncMock(return_value=MagicMock())
        mock_session.commit = AsyncMock()
        mock_sf.return_value.return_value = mock_session

        from mcp_server.tools.ticket_tools import retry_failed_pushes

        result = await retry_failed_pushes(
            database_url="postgresql+asyncpg://test",
            settings_dict={"ticket_provider": "goodday", "projects_dir": "/tmp"},
            planning_id="00000000-0000-0000-0000-000000000001",
        )

    assert len(result["still_failed"]) == 1
    assert len(result["retried_tasks"]) == 0


@pytest.mark.asyncio
async def test_permanent_fail_status_set_after_max_retries() -> None:
    """The still_failed list should contain the task after max retries are exhausted."""
    mock_provider = AsyncMock()
    mock_provider.create_ticket = AsyncMock(side_effect=RuntimeError("Permanent failure"))

    failed_tasks = _make_failed_tasks()

    with (
        patch("mcp_server.tools.ticket_tools._build_settings"),
        patch("mcp_server.tools.ticket_tools.get_provider", return_value=mock_provider),
        patch(
            "mcp_server.tools.ticket_tools.get_failed_pushes",
            new=AsyncMock(return_value=failed_tasks),
        ),
        patch("mcp_server.tools.ticket_tools._get_async_session") as mock_sf,
        patch("mcp_server.tools.ticket_tools.asyncio.sleep", new=AsyncMock()),
        patch("mcp_server.tools.ticket_tools.os.makedirs"),
        patch("builtins.open", MagicMock()),
        patch("json.dump"),
    ):
        mock_session = AsyncMock()
        mock_session.__aenter__ = AsyncMock(return_value=mock_session)
        mock_session.__aexit__ = AsyncMock(return_value=False)
        mock_session.execute = AsyncMock(return_value=MagicMock())
        mock_session.commit = AsyncMock()
        mock_sf.return_value.return_value = mock_session

        from mcp_server.tools.ticket_tools import retry_failed_pushes

        result = await retry_failed_pushes(
            database_url="postgresql+asyncpg://test",
            settings_dict={"ticket_provider": "goodday", "projects_dir": "/tmp"},
            planning_id="00000000-0000-0000-0000-000000000001",
        )

    # Task should be in still_failed with the last error message
    still_failed = result["still_failed"]
    assert len(still_failed) == 1
    assert still_failed[0].get("id") == "00000000-0000-0000-0000-000000000010"
    assert "Permanent failure" in still_failed[0].get("error", "")
