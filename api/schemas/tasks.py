"""Pydantic schemas for tasks API endpoints."""

from typing import List, Optional

from pydantic import BaseModel


class AssignTaskRequest(BaseModel):
    """Request body for assigning a task to a user."""

    task_id: str
    user_email: str
    role: str  # dev|reviewer|qa|pm


class AssignTaskResponse(BaseModel):
    """Response returned after a task assignment."""

    id: str
    task_id: str
    user_email: str
    role: Optional[str] = None
    assigned_at: str


class TaskResponse(BaseModel):
    """Full task record representation."""

    id: str
    planning_id: str
    type: str
    summary: str
    description: Optional[str] = None
    parent_id: Optional[str] = None
    priority: Optional[str] = None
    story_points: Optional[int] = None
    sprint: Optional[str] = None
    milestone: Optional[str] = None
    labels: Optional[List[str]] = None
    assigned_to: Optional[str] = None
    goodday_id: Optional[str] = None
    status: str
    created_at: str
    updated_at: str
