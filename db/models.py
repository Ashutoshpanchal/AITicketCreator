"""SQLAlchemy ORM models for AITicketCreator database schema."""

import uuid
from datetime import datetime
from typing import Any, Optional

from sqlalchemy import (
    ARRAY,
    JSON,
    TEXT,
    UUID,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    """Base class for all SQLAlchemy models."""

    def __repr__(self) -> str:
        """Return string representation of the model instance."""
        obj_id = self.__dict__.get("id")
        return f"<{self.__class__.__name__} id={obj_id}>"


class Planning(Base):
    """Planning record representing a project brief and its processing state."""

    __tablename__ = "planning"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    project_name: Mapped[str] = mapped_column(TEXT, nullable=False)
    brief_doc: Mapped[str] = mapped_column(TEXT, nullable=False)
    brief_hash: Mapped[str] = mapped_column(TEXT, nullable=False, unique=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    parent_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("planning.id"), nullable=True
    )
    plan_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    status: Mapped[str] = mapped_column(String(50), default="pending", nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("now()"), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=text("now()"),
        nullable=False,
    )

    tasks: Mapped[list["Task"]] = relationship(
        "Task", back_populates="planning", cascade="all, delete-orphan"
    )
    parent: Mapped["Planning | None"] = relationship(
        "Planning", remote_side="Planning.id", backref="children"
    )

    __table_args__ = (
        Index("idx_planning_hash", "brief_hash"),
        Index("idx_planning_project", "project_name"),
    )

    def to_dict(self) -> dict[str, Any]:
        """Convert planning record to dictionary."""
        d = self.__dict__
        row_id = d.get("id")
        parent_id = d.get("parent_id")
        created_at: datetime | None = d.get("created_at")
        updated_at: datetime | None = d.get("updated_at")
        return {
            "id": str(row_id) if row_id else None,
            "project_name": d.get("project_name"),
            "brief_doc": d.get("brief_doc"),
            "brief_hash": d.get("brief_hash"),
            "version": d.get("version"),
            "parent_id": str(parent_id) if parent_id else None,
            "plan_json": d.get("plan_json"),
            "status": d.get("status"),
            "created_at": created_at.isoformat() if created_at else None,
            "updated_at": updated_at.isoformat() if updated_at else None,
        }


class Task(Base):
    """Task record representing an Epic, Story, or Task within a planning."""

    __tablename__ = "tasks"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    planning_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("planning.id", ondelete="CASCADE"),
        nullable=False,
    )
    type: Mapped[str] = mapped_column(String(20), nullable=False)
    summary: Mapped[str] = mapped_column(String(80), nullable=False)
    description: Mapped[str | None] = mapped_column(TEXT, nullable=True)
    parent_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tasks.id"), nullable=True
    )
    priority: Mapped[str | None] = mapped_column(String(20), nullable=True)
    story_points: Mapped[int | None] = mapped_column(Integer, nullable=True)
    sprint: Mapped[str | None] = mapped_column(String(100), nullable=True)
    milestone: Mapped[str | None] = mapped_column(String(100), nullable=True)
    labels: Mapped[list[str] | None] = mapped_column(ARRAY(TEXT), nullable=True)
    blocked_by: Mapped[list[str] | None] = mapped_column(ARRAY(UUID), nullable=True)
    assigned_to: Mapped[str | None] = mapped_column(TEXT, nullable=True)
    goodday_id: Mapped[str | None] = mapped_column(TEXT, nullable=True)
    status: Mapped[str] = mapped_column(String(50), default="pending", nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("now()"), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=text("now()"),
        nullable=False,
    )

    planning: Mapped[Planning] = relationship("Planning", back_populates="tasks")
    assignments: Mapped[list["TaskAssignment"]] = relationship(
        "TaskAssignment", back_populates="task", cascade="all, delete-orphan"
    )
    children: Mapped[list["Task"]] = relationship(
        "Task", foreign_keys=[parent_id], back_populates="parent"
    )
    parent: Mapped[Optional["Task"]] = relationship(
        "Task", foreign_keys=[parent_id], back_populates="children", remote_side="Task.id"
    )

    __table_args__ = (
        Index("idx_tasks_planning", "planning_id"),
        Index("idx_tasks_parent", "parent_id"),
        Index("idx_tasks_status", "status"),
    )

    def to_dict(self) -> dict[str, Any]:
        """Convert task record to dictionary."""
        d = self.__dict__
        row_id = d.get("id")
        planning_id = d.get("planning_id")
        parent_id = d.get("parent_id")
        blocked_by = d.get("blocked_by")
        created_at: datetime | None = d.get("created_at")
        updated_at: datetime | None = d.get("updated_at")
        return {
            "id": str(row_id) if row_id else None,
            "planning_id": str(planning_id) if planning_id else None,
            "type": d.get("type"),
            "summary": d.get("summary"),
            "description": d.get("description"),
            "parent_id": str(parent_id) if parent_id else None,
            "priority": d.get("priority"),
            "story_points": d.get("story_points"),
            "sprint": d.get("sprint"),
            "milestone": d.get("milestone"),
            "labels": d.get("labels"),
            "blocked_by": [str(b) for b in blocked_by] if blocked_by else None,
            "assigned_to": d.get("assigned_to"),
            "goodday_id": d.get("goodday_id"),
            "status": d.get("status"),
            "created_at": created_at.isoformat() if created_at else None,
            "updated_at": updated_at.isoformat() if updated_at else None,
        }


class TaskAssignment(Base):
    """Assignment record linking a task to a user with a specific role."""

    __tablename__ = "task_assignments"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    task_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("tasks.id", ondelete="CASCADE"),
        nullable=False,
    )
    user_email: Mapped[str] = mapped_column(TEXT, nullable=False)
    role: Mapped[str | None] = mapped_column(String(20), nullable=True)
    assigned_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("now()"), nullable=False
    )

    task: Mapped[Task] = relationship("Task", back_populates="assignments")

    __table_args__ = (Index("idx_assignments_task", "task_id"),)

    def to_dict(self) -> dict[str, Any]:
        """Convert task assignment record to dictionary."""
        d = self.__dict__
        row_id = d.get("id")
        task_id = d.get("task_id")
        assigned_at: datetime | None = d.get("assigned_at")
        return {
            "id": str(row_id) if row_id else None,
            "task_id": str(task_id) if task_id else None,
            "user_email": d.get("user_email"),
            "role": d.get("role"),
            "assigned_at": assigned_at.isoformat() if assigned_at else None,
        }


class Job(Base):
    """Background job tracking record for async pipeline operations."""

    __tablename__ = "jobs"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    status: Mapped[str | None] = mapped_column(String(20), nullable=True)
    result: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    error: Mapped[str | None] = mapped_column(TEXT, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("now()"), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=text("now()"),
        nullable=False,
    )

    __table_args__ = (Index("idx_jobs_status", "status"),)

    def to_dict(self) -> dict[str, Any]:
        """Convert job record to dictionary."""
        d = self.__dict__
        row_id = d.get("id")
        created_at: datetime | None = d.get("created_at")
        updated_at: datetime | None = d.get("updated_at")
        return {
            "id": str(row_id) if row_id else None,
            "status": d.get("status"),
            "result": d.get("result"),
            "error": d.get("error"),
            "created_at": created_at.isoformat() if created_at else None,
            "updated_at": updated_at.isoformat() if updated_at else None,
        }
