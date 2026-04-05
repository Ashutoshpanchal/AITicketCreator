"""FastAPI router for task endpoints."""

import logging
from typing import Any

from fastapi import APIRouter, HTTPException, Request

from api.schemas.tasks import AssignTaskRequest, AssignTaskResponse, TaskResponse

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/tasks", tags=["tasks"])


@router.post("/assign", response_model=AssignTaskResponse, status_code=201)
async def assign_task(body: AssignTaskRequest, request: Request) -> AssignTaskResponse:
    """Assign a task to a user with a given role.

    Args:
        body: Request body with task_id, user_email, and role.
        request: FastAPI request for accessing app state.

    Returns:
        AssignTaskResponse with the created assignment data.

    Raises:
        HTTPException: If the assignment fails.
    """
    mcp_client = request.app.state.mcp_client
    try:
        data: dict[str, Any] = await mcp_client.call_tool(
            "tool_assign_task",
            {
                "task_id": body.task_id,
                "user_email": body.user_email,
                "role": body.role,
            },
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
async def list_tasks(planning_id: str, request: Request) -> list[TaskResponse]:
    """List all tasks for a given planning.

    Args:
        planning_id: UUID of the planning record.
        request: FastAPI request for accessing app state.

    Returns:
        List of TaskResponse objects for the planning.

    Raises:
        HTTPException: If retrieval fails.
    """
    mcp_client = request.app.state.mcp_client
    try:
        data: dict[str, Any] = await mcp_client.call_tool(
            "tool_get_task_diff",
            {"planning_id": planning_id},
        )
    except Exception as exc:
        logger.exception("Failed to list tasks for planning %s: %s", planning_id, exc)
        raise HTTPException(status_code=500, detail="Failed to retrieve tasks") from exc

    tasks: list[dict[str, Any]] = data.get("existing_tasks", [])
    return [
        TaskResponse(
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
            status=t.get("status", "pending"),
            created_at=t.get("created_at", ""),
            updated_at=t.get("updated_at", ""),
        )
        for t in tasks
    ]


@router.get("/failed/{planning_id}", response_model=list[TaskResponse])
async def get_failed_tasks(planning_id: str, request: Request) -> list[TaskResponse]:
    """Get tasks that failed to push for a given planning.

    Args:
        planning_id: UUID of the planning record.
        request: FastAPI request for accessing app state.

    Returns:
        List of TaskResponse objects with status='failed' or 'permanently_failed'.

    Raises:
        HTTPException: If retrieval fails.
    """
    mcp_client = request.app.state.mcp_client
    try:
        failed: list[dict[str, Any]] = await mcp_client.call_tool(
            "get_failed_pushes_tool",
            {"planning_id": planning_id},
        )
    except Exception as exc:
        logger.exception(
            "Failed to get failed tasks for planning %s: %s", planning_id, exc
        )
        raise HTTPException(status_code=500, detail="Failed to retrieve failed tasks") from exc

    if not isinstance(failed, list):
        failed = []

    return [
        TaskResponse(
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
            status=t.get("status", "failed"),
            created_at=t.get("created_at", ""),
            updated_at=t.get("updated_at", ""),
        )
        for t in failed
    ]
