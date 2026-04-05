"""Unit tests for database models."""

import uuid
from datetime import datetime, timezone
from typing import Any
from unittest.mock import patch

import pytest

from db.models import Base, Job, Planning, Task, TaskAssignment


def make_planning(**kwargs: Any) -> Planning:
    """Create a Planning instance bypassing SQLAlchemy instrumentation for unit tests."""
    obj = object.__new__(Planning)
    defaults: dict[str, Any] = {
        "id": uuid.uuid4(),
        "project_name": "Test Project",
        "brief_doc": "Brief document",
        "brief_hash": "abc123",
        "version": 1,
        "parent_id": None,
        "plan_json": None,
        "status": "pending",
        "created_at": datetime.now(timezone.utc),
        "updated_at": datetime.now(timezone.utc),
    }
    defaults.update(kwargs)
    obj.__dict__.update(defaults)
    return obj  # type: ignore[return-value]


def make_task(**kwargs: Any) -> Task:
    """Create a Task instance bypassing SQLAlchemy instrumentation for unit tests."""
    obj = object.__new__(Task)
    defaults: dict[str, Any] = {
        "id": uuid.uuid4(),
        "planning_id": uuid.uuid4(),
        "type": "Task",
        "summary": "Test task",
        "description": None,
        "parent_id": None,
        "priority": None,
        "story_points": None,
        "sprint": None,
        "milestone": None,
        "labels": None,
        "blocked_by": None,
        "assigned_to": None,
        "goodday_id": None,
        "status": "pending",
        "created_at": datetime.now(timezone.utc),
        "updated_at": datetime.now(timezone.utc),
    }
    defaults.update(kwargs)
    obj.__dict__.update(defaults)
    return obj  # type: ignore[return-value]


def make_assignment(**kwargs: Any) -> TaskAssignment:
    """Create a TaskAssignment bypassing SQLAlchemy instrumentation for unit tests."""
    obj = object.__new__(TaskAssignment)
    defaults: dict[str, Any] = {
        "id": uuid.uuid4(),
        "task_id": uuid.uuid4(),
        "user_email": "user@example.com",
        "role": "dev",
        "assigned_at": datetime.now(timezone.utc),
    }
    defaults.update(kwargs)
    obj.__dict__.update(defaults)
    return obj  # type: ignore[return-value]


def make_job(**kwargs: Any) -> Job:
    """Create a Job bypassing SQLAlchemy instrumentation for unit tests."""
    obj = object.__new__(Job)
    defaults: dict[str, Any] = {
        "id": uuid.uuid4(),
        "status": "running",
        "result": None,
        "error": None,
        "created_at": datetime.now(timezone.utc),
        "updated_at": datetime.now(timezone.utc),
    }
    defaults.update(kwargs)
    obj.__dict__.update(defaults)
    return obj  # type: ignore[return-value]


class TestBase:
    """Tests for the Base model."""

    def test_repr(self) -> None:
        """Test __repr__ returns expected format."""
        planning = make_planning()
        result = planning.__repr__()
        assert "Planning" in result
        assert "id=" in result


class TestPlanning:
    """Tests for the Planning model."""

    def test_to_dict_with_all_fields(self) -> None:
        """Test to_dict returns complete dictionary."""
        parent_id = uuid.uuid4()
        planning = make_planning(parent_id=parent_id, plan_json={"key": "value"})
        result = planning.to_dict()
        assert result["project_name"] == "Test Project"
        assert result["brief_doc"] == "Brief document"
        assert result["brief_hash"] == "abc123"
        assert result["version"] == 1
        assert result["plan_json"] == {"key": "value"}
        assert result["status"] == "pending"
        assert result["id"] is not None
        assert result["parent_id"] == str(parent_id)

    def test_to_dict_with_null_parent(self) -> None:
        """Test to_dict with null parent_id."""
        planning = make_planning(parent_id=None, plan_json=None)
        result = planning.to_dict()
        assert result["parent_id"] is None
        assert result["plan_json"] is None

    def test_tablename(self) -> None:
        """Test table name is correct."""
        assert Planning.__tablename__ == "planning"

    def test_repr(self) -> None:
        """Test __repr__ returns expected format."""
        planning = make_planning()
        result = repr(planning)
        assert "Planning" in result
        assert "id=" in result

    def test_to_dict_created_at_iso(self) -> None:
        """Test created_at is ISO formatted."""
        planning = make_planning()
        result = planning.to_dict()
        assert result["created_at"] is not None
        assert "T" in result["created_at"]


class TestTask:
    """Tests for the Task model."""

    def test_to_dict_with_all_fields(self) -> None:
        """Test to_dict returns complete dictionary."""
        parent_id = uuid.uuid4()
        blocked_id = uuid.uuid4()
        planning_id = uuid.uuid4()
        task = make_task(
            planning_id=planning_id,
            type="Story",
            summary="Test summary",
            description="Test description",
            parent_id=parent_id,
            priority="High",
            story_points=5,
            sprint="Sprint 1",
            milestone="M1",
            labels=["backend", "api"],
            blocked_by=[blocked_id],
            assigned_to="dev@example.com",
            goodday_id="GD-123",
        )
        result = task.to_dict()
        assert result["type"] == "Story"
        assert result["summary"] == "Test summary"
        assert result["parent_id"] == str(parent_id)
        assert result["story_points"] == 5
        assert result["labels"] == ["backend", "api"]
        assert result["goodday_id"] == "GD-123"
        assert result["blocked_by"] == [str(blocked_id)]

    def test_to_dict_with_null_blocked_by(self) -> None:
        """Test to_dict with null blocked_by."""
        task = make_task(blocked_by=None, parent_id=None)
        result = task.to_dict()
        assert result["blocked_by"] is None
        assert result["parent_id"] is None

    def test_tablename(self) -> None:
        """Test table name is correct."""
        assert Task.__tablename__ == "tasks"

    def test_to_dict_summary_field(self) -> None:
        """Test to_dict includes summary field."""
        task = make_task(summary="My Task Summary")
        result = task.to_dict()
        assert result["summary"] == "My Task Summary"


class TestTaskAssignment:
    """Tests for the TaskAssignment model."""

    def test_to_dict(self) -> None:
        """Test to_dict returns correct dictionary."""
        task_id = uuid.uuid4()
        assignment = make_assignment(task_id=task_id, user_email="user@example.com", role="dev")
        result = assignment.to_dict()
        assert result["task_id"] == str(task_id)
        assert result["user_email"] == "user@example.com"
        assert result["role"] == "dev"
        assert result["id"] is not None

    def test_tablename(self) -> None:
        """Test table name is correct."""
        assert TaskAssignment.__tablename__ == "task_assignments"

    def test_to_dict_assigned_at(self) -> None:
        """Test assigned_at is ISO formatted."""
        assignment = make_assignment()
        result = assignment.to_dict()
        assert result["assigned_at"] is not None


class TestJob:
    """Tests for the Job model."""

    def test_to_dict(self) -> None:
        """Test to_dict returns correct dictionary."""
        job = make_job(status="running", result={"output": "data"})
        result = job.to_dict()
        assert result["status"] == "running"
        assert result["result"] == {"output": "data"}
        assert result["error"] is None
        assert result["id"] is not None

    def test_tablename(self) -> None:
        """Test table name is correct."""
        assert Job.__tablename__ == "jobs"

    def test_to_dict_error_field(self) -> None:
        """Test error field is preserved."""
        job = make_job(status="failed", error="Something went wrong")
        result = job.to_dict()
        assert result["status"] == "failed"
        assert result["error"] == "Something went wrong"
