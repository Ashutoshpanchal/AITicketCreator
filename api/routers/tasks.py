"""FastAPI router for task endpoints."""

import logging
from typing import Any

from fastapi import APIRouter, HTTPException

from api.config import get_settings
from api.schemas.tasks import AssignTaskRequest, AssignTaskResponse, TaskResponse
from api.services.db import assign_task as db_assign_task
from api.services.db import get_failed_tasks, get_task_diff

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/tasks", tags=["tasks"])


def _task_response(t: dict[str, Any], default_status: str = "pending") -> TaskResponse:
    """Build a TaskResponse from a task dict.

    Args:
        t: Task dictionary from the database.
        default_status: Fallback status if not present in dict.

    Returns:
        TaskResponse instance.
    """
    return TaskResponse(
        id=t.get("id", ""),
        planning_id=t.get("planning_id", ""),
        type=t.get("type", "Task"),
        summary=t.get("summary", ""),
        description=t.get("description"),
        parent_id=t.get("parent_id"),
        priority=t.get("priority"),
        story_points=t.get("story_points"),
        sprint=t.get("sprint"),
        milestone=t.get("milestone"),
        labels=t.get("labels"),
        assigned_to=t.get("assigned_to"),
        goodday_id=t.get("goodday_id"),
        status=t.get("status", default_status),
        created_at=t.get("created_at", ""),
        updated_at=t.get("updated_at", ""),
    )


@router.post("/assign", response_model=AssignTaskResponse, status_code=201)
async def assign_task(body: AssignTaskRequest) -> AssignTaskResponse:
    """Assign a task to a user with a given role.

    Args:
        body: Request body with task_id, user_email, and role.

    Returns:
        AssignTaskResponse with the created assignment data.

    Raises:
        HTTPException: If the assignment fails.
    """
    settings = get_settings()
    try:
        data = await db_assign_task(
            settings.database_url, body.task_id, body.user_email, body.role
        )
    except Exception as exc:
        logger.exception("Failed to assign task %s: %s", body.task_id, exc)
        raise HTTPException(status_code=500, detail="Failed to assign task") from exc

    if data.get("error"):
        raise HTTPException(status_code=400, detail=data["error"])

    return AssignTaskResponse(
        id=data.get("id", ""),
        task_id=data.get("task_id", ""),
        user_email=data.get("user_email", ""),
        role=data.get("role"),
        assigned_at=data.get("assigned_at", ""),
    )


@router.get("/{planning_id}", response_model=list[TaskResponse])
async def list_tasks(planning_id: str) -> list[TaskResponse]:
    """List all tasks for a given planning.

    Args:
        planning_id: UUID of the planning record.

    Returns:
        List of TaskResponse objects for the planning.

    Raises:
        HTTPException: If retrieval fails.
    """
    settings = get_settings()
    try:
        data = await get_task_diff(settings.database_url, planning_id)
    except Exception as exc:
        logger.exception("Failed to list tasks for planning %s: %s", planning_id, exc)
        raise HTTPException(status_code=500, detail="Failed to retrieve tasks") from exc

    return [_task_response(t) for t in data.get("existing_tasks", [])]


@router.get("/failed/{planning_id}", response_model=list[TaskResponse])
async def list_failed_tasks(planning_id: str) -> list[TaskResponse]:
    """Get tasks that failed to push for a given planning.

    Args:
        planning_id: UUID of the planning record.

    Returns:
        List of TaskResponse objects with status='failed' or 'permanently_failed'.

    Raises:
        HTTPException: If retrieval fails.
    """
    settings = get_settings()
    try:
        failed = await get_failed_tasks(settings.database_url, planning_id)
    except Exception as exc:
        logger.exception("Failed to get failed tasks for planning %s: %s", planning_id, exc)
        raise HTTPException(status_code=500, detail="Failed to retrieve failed tasks") from exc

    return [_task_response(t, default_status="failed") for t in failed]
