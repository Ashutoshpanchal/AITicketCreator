"""Ticket service — provider push and retry operations."""

import asyncio
import json
import logging
import os
import uuid
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

from api.providers.factory import get_provider
from db.models import Task

logger = logging.getLogger(__name__)

_TYPE_ORDER = {"Epic": 0, "Story": 1, "Task": 2}
_RATE_LIMIT_DELAY = 0.1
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


async def push_to_provider(
    database_url: str,
    planning_id: str,
) -> dict[str, Any]:
    """Push pending tasks for a planning to the configured ticket provider.

    Tasks are pushed in order: Epic -> Story -> Task.
    Provider IDs are written back to the tasks table on success.

    Args:
        database_url: Database connection URL.
        planning_id: Planning record UUID string.

    Returns:
        Dictionary with 'pushed_tasks' and 'failed_tasks' lists.
    """
    from api.config import get_settings
    settings = get_settings()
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

    sorted_tasks = sorted(
        tasks,
        key=lambda t: _TYPE_ORDER.get(t.type or "Task", 2),
    )

    for task in sorted_tasks:
        ticket_data: dict[str, Any] = {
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
            provider_id = provider_result.get("provider_id") or provider_result.get("id")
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

        await asyncio.sleep(_RATE_LIMIT_DELAY)

    return {"pushed_tasks": pushed_tasks, "failed_tasks": failed_tasks}


async def retry_failed_pushes(
    database_url: str,
    planning_id: str,
) -> dict[str, Any]:
    """Retry failed tasks with exponential backoff (max 3 retries).

    After 3 failures a task is set to 'permanently_failed'.

    Args:
        database_url: Database connection URL.
        planning_id: Planning record UUID string.

    Returns:
        Dictionary with 'retried_tasks' and 'still_failed' lists.
    """
    from api.config import get_settings
    from api.services.db import get_failed_tasks
    settings = get_settings()
    provider = get_provider(settings)
    failed_tasks = await get_failed_tasks(database_url, planning_id)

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
                provider_id = provider_result.get("provider_id") or provider_result.get("id")
                async with session_factory() as session:
                    await session.execute(
                        update(Task)
                        .where(Task.id == task_uuid)
                        .values(goodday_id=str(provider_id) if provider_id else None, status="pushed")
                    )
                    await session.commit()
                retried_tasks.append({**task_data, "goodday_id": str(provider_id) if provider_id else None})
                success = True
                logger.info("Retry succeeded for task %s on attempt %d.", task_id, attempt + 1)
                break
            except Exception as exc:  # pylint: disable=broad-except
                last_error = str(exc)
                logger.warning("Retry %d/%d failed for task %s: %s", attempt + 1, _MAX_RETRIES, task_id, exc)

        if not success:
            async with session_factory() as session:
                await session.execute(
                    update(Task).where(Task.id == task_uuid).values(status="permanently_failed")
                )
                await session.commit()
            still_failed.append({**task_data, "error": last_error})
            logger.error("Task %s permanently failed after %d retries.", task_id, _MAX_RETRIES)

    if still_failed:
        projects_dir = settings.projects_dir
        project_dir = os.path.join(projects_dir, planning_id)
        os.makedirs(project_dir, exist_ok=True)
        failed_path = os.path.join(project_dir, "failed_tasks.json")
        try:
            with open(failed_path, "w", encoding="utf-8") as fh:
                json.dump(still_failed, fh, indent=2)
        except OSError as exc:
            logger.error("Could not save failed_tasks.json: %s", exc)

    return {"retried_tasks": retried_tasks, "still_failed": still_failed}
