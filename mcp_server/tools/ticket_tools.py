"""Ticket tools for MCP Server - provider push operations."""

import asyncio
import json
import logging
import os
import uuid
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

from db.models import Task
from mcp_server.config import MCPSettings
from mcp_server.providers.factory import get_provider

logger = logging.getLogger(__name__)

# Push order by task type
_TYPE_ORDER = {"Epic": 0, "Story": 1, "Task": 2}

# Rate limit: 10 requests per second
_RATE_LIMIT_DELAY = 0.1

# Retry config
_MAX_RETRIES = 3
_BASE_BACKOFF = 1.0


def _get_async_session(database_url: str) -> Any:
    """Create async SQLAlchemy session factory.

    Args:
        database_url: Database connection URL.

    Returns:
        Async session factory.
    """
    engine = create_async_engine(database_url, echo=False)
    return sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


def _build_settings(settings_dict: dict[str, Any]) -> MCPSettings:
    """Build an MCPSettings instance from a dictionary.

    Args:
        settings_dict: Dictionary of settings values.

    Returns:
        MCPSettings instance populated with the provided values.
    """
    return MCPSettings(**settings_dict)


async def push_to_provider(
    database_url: str,
    settings_dict: dict[str, Any],
    planning_id: str,
) -> dict[str, Any]:
    """Push pending tasks for a planning to the configured ticket provider.

    Tasks are pushed in order: Epic -> Story -> Task.
    A single task failure does not stop the full push.
    Provider IDs (goodday_id) are written back to the tasks table on success.

    Rate limit: 10 requests per second via asyncio.sleep between calls.

    Args:
        database_url: Database connection URL.
        settings_dict: Dictionary of MCPSettings values.
        planning_id: Planning record UUID string.

    Returns:
        Dictionary with "pushed_tasks" and "failed_tasks" lists.
    """
    settings = _build_settings(settings_dict)
    provider = get_provider(settings)
    plan_uuid = uuid.UUID(planning_id)

    session_factory = _get_async_session(database_url)
    pushed_tasks: list[dict[str, Any]] = []
    failed_tasks: list[dict[str, Any]] = []

    async with session_factory() as session:
        result = await session.execute(
            select(Task)
            .where(Task.planning_id == plan_uuid)
            .where(Task.status == "pending")
        )
        tasks = result.scalars().all()

    # Sort by type order
    sorted_tasks = sorted(
        tasks,
        key=lambda t: _TYPE_ORDER.get(t.type or "Task", 2),
    )

    for task in sorted_tasks:
        ticket_data = {
            "id": str(task.id),
            "type": task.type,
            "summary": task.summary,
            "description": task.description or "",
            "priority": task.priority or "Medium",
            "story_points": task.story_points,
            "sprint": task.sprint,
            "milestone": task.milestone,
            "labels": task.labels or [],
            "parent_id": str(task.parent_id) if task.parent_id else None,
        }
        try:
            provider_result = await provider.create_ticket(ticket_data)
            provider_id = provider_result.get("id") or provider_result.get("goodday_id")
            # Write provider_id back to DB
            async with session_factory() as session:
                await session.execute(
                    update(Task)
                    .where(Task.id == task.id)
                    .values(goodday_id=str(provider_id) if provider_id else None, status="pushed")
                )
                await session.commit()
            pushed_tasks.append({**ticket_data, "goodday_id": str(provider_id) if provider_id else None})
            logger.info("Pushed task %s -> provider_id=%s", task.id, provider_id)
        except Exception as exc:  # pylint: disable=broad-except
            logger.error("Failed to push task %s: %s", task.id, exc)
            async with session_factory() as session:
                await session.execute(
                    update(Task).where(Task.id == task.id).values(status="failed")
                )
                await session.commit()
            failed_tasks.append({**ticket_data, "error": str(exc)})

        # Rate limit: 10 req/sec
        await asyncio.sleep(_RATE_LIMIT_DELAY)

    return {"pushed_tasks": pushed_tasks, "failed_tasks": failed_tasks}


async def get_failed_pushes(
    database_url: str,
    planning_id: str,
) -> list[dict[str, Any]]:
    """Return tasks with status='failed' for a given planning.

    Args:
        database_url: Database connection URL.
        planning_id: Planning record UUID string.

    Returns:
        List of failed task dictionaries.
    """
    plan_uuid = uuid.UUID(planning_id)
    session_factory = _get_async_session(database_url)
    async with session_factory() as session:
        result = await session.execute(
            select(Task)
            .where(Task.planning_id == plan_uuid)
            .where(Task.status == "failed")
        )
        tasks = result.scalars().all()
    return [t.to_dict() for t in tasks]


async def retry_failed_pushes(
    database_url: str,
    settings_dict: dict[str, Any],
    planning_id: str,
) -> dict[str, Any]:
    """Retry failed tasks with exponential backoff (1s -> 2s -> 4s, max 3 retries).

    After 3 consecutive failures a task is set to 'permanently_failed'.
    Results are saved to projects/{project_name}/failed_tasks.json.

    Args:
        database_url: Database connection URL.
        settings_dict: Dictionary of MCPSettings values.
        planning_id: Planning record UUID string.

    Returns:
        Dictionary with "retried_tasks" and "still_failed" lists.
    """
    settings = _build_settings(settings_dict)
    provider = get_provider(settings)
    failed_tasks = await get_failed_pushes(database_url, planning_id)

    retried_tasks: list[dict[str, Any]] = []
    still_failed: list[dict[str, Any]] = []

    session_factory = _get_async_session(database_url)

    for task_data in failed_tasks:
        task_id = task_data.get("id")
        if not task_id:
            continue

        task_uuid = uuid.UUID(str(task_id))
        success = False
        last_error = ""

        for attempt in range(_MAX_RETRIES):
            backoff = _BASE_BACKOFF * (2 ** attempt)
            await asyncio.sleep(backoff)
            try:
                provider_result = await provider.create_ticket(task_data)
                provider_id = provider_result.get("id") or provider_result.get("goodday_id")
                async with session_factory() as session:
                    await session.execute(
                        update(Task)
                        .where(Task.id == task_uuid)
                        .values(
                            goodday_id=str(provider_id) if provider_id else None,
                            status="pushed",
                        )
                    )
                    await session.commit()
                retried_tasks.append({**task_data, "goodday_id": str(provider_id) if provider_id else None})
                success = True
                logger.info("Retry succeeded for task %s on attempt %d.", task_id, attempt + 1)
                break
            except Exception as exc:  # pylint: disable=broad-except
                last_error = str(exc)
                logger.warning(
                    "Retry attempt %d/%d failed for task %s: %s",
                    attempt + 1,
                    _MAX_RETRIES,
                    task_id,
                    exc,
                )

        if not success:
            async with session_factory() as session:
                await session.execute(
                    update(Task)
                    .where(Task.id == task_uuid)
                    .values(status="permanently_failed")
                )
                await session.commit()
            still_failed.append({**task_data, "error": last_error})
            logger.error("Task %s permanently failed after %d retries.", task_id, _MAX_RETRIES)

    # Save still_failed to projects directory
    if still_failed:
        projects_dir = settings.projects_dir
        project_dir = os.path.join(projects_dir, planning_id)
        os.makedirs(project_dir, exist_ok=True)
        failed_path = os.path.join(project_dir, "failed_tasks.json")
        try:
            with open(failed_path, "w", encoding="utf-8") as fh:
                json.dump(still_failed, fh, indent=2)
            logger.info("Saved %d permanently failed tasks to %s.", len(still_failed), failed_path)
        except OSError as exc:
            logger.error("Could not save failed_tasks.json: %s", exc)

    return {"retried_tasks": retried_tasks, "still_failed": still_failed}
