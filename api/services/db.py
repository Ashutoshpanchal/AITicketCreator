"""Database service — pure DB operations, no orchestration."""

import hashlib
import logging
import uuid
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

from db.models import Job, Planning, Task, TaskAssignment

logger = logging.getLogger(__name__)


def _get_async_session(database_url: str) -> Any:
    """Create async SQLAlchemy session factory.

    Args:
        database_url: Database connection URL.

    Returns:
        Async session factory.
    """
    engine = create_async_engine(database_url, echo=False)
    return sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


def _hash_brief(brief_doc: str) -> str:
    """Compute SHA256 hash of brief document.

    Args:
        brief_doc: The brief document text.

    Returns:
        Hex digest of SHA256 hash.
    """
    return hashlib.sha256(brief_doc.encode("utf-8")).hexdigest()


async def check_duplicate(database_url: str, brief_doc: str) -> dict[str, Any]:
    """Check if a planning record with the same brief already exists.

    Args:
        database_url: Database connection URL.
        brief_doc: Project brief document text.

    Returns:
        Dictionary with 'exists' boolean and 'planning_id' if found.
    """
    brief_hash = _hash_brief(brief_doc)
    session_factory = _get_async_session(database_url)
    async with session_factory() as session:
        result = await session.execute(
            select(Planning).where(Planning.brief_hash == brief_hash)
        )
        existing = result.scalar_one_or_none()
        if existing:
            return {"exists": True, "planning_id": str(existing.id)}
        return {"exists": False, "planning_id": None}


async def create_planning(
    database_url: str, project_name: str, brief_doc: str
) -> dict[str, Any]:
    """Create a new planning record in the database.

    Args:
        database_url: Database connection URL.
        project_name: Name of the project.
        brief_doc: Project brief document text.

    Returns:
        Dictionary with created planning record data.
    """
    brief_hash = _hash_brief(brief_doc)
    session_factory = _get_async_session(database_url)
    async with session_factory() as session:
        result = await session.execute(
            select(Planning)
            .where(Planning.project_name == project_name)
            .order_by(Planning.version.desc())
        )
        previous = result.scalars().first()
        version = (previous.version + 1) if previous else 1
        parent_id = previous.id if previous else None

        planning = Planning(
            id=uuid.uuid4(),
            project_name=project_name,
            brief_doc=brief_doc,
            brief_hash=brief_hash,
            version=version,
            parent_id=parent_id,
            status="pending",
        )
        session.add(planning)
        await session.commit()
        await session.refresh(planning)
        return planning.to_dict()


async def get_task_diff(database_url: str, planning_id: str) -> dict[str, Any]:
    """Get existing tasks for a planning from the database.

    Args:
        database_url: Database connection URL.
        planning_id: Planning record UUID string.

    Returns:
        Dictionary with 'existing_tasks' list and 'existing_summaries' set.
    """
    plan_uuid = uuid.UUID(planning_id)
    session_factory = _get_async_session(database_url)
    async with session_factory() as session:
        result = await session.execute(
            select(Task).where(Task.planning_id == plan_uuid)
        )
        existing = result.scalars().all()
        existing_summaries = {t.summary for t in existing}
        return {
            "existing_tasks": [t.to_dict() for t in existing],
            "existing_summaries": list(existing_summaries),
            "planning_id": planning_id,
        }


async def save_tasks(
    database_url: str, planning_id: str, tasks: list[dict[str, Any]]
) -> dict[str, Any]:
    """Save a list of tasks to the database for a planning.

    Args:
        database_url: Database connection URL.
        planning_id: Planning record UUID string.
        tasks: List of task dictionaries to save.

    Returns:
        Dictionary with saved task count and task IDs.
    """
    plan_uuid = uuid.UUID(planning_id)
    session_factory = _get_async_session(database_url)
    saved_ids: list[str] = []
    async with session_factory() as session:
        id_map: dict[str, uuid.UUID] = {}
        task_objects: list[Task] = []

        for task_data in tasks:
            task_id = uuid.uuid4()
            temp_id = task_data.get("id")
            if temp_id:
                id_map[str(temp_id)] = task_id

            parent_id: uuid.UUID | None = None
            if task_data.get("parent_id") and str(task_data["parent_id"]) in id_map:
                parent_id = id_map[str(task_data["parent_id"])]

            task = Task(
                id=task_id,
                planning_id=plan_uuid,
                type=task_data.get("type", "Task"),
                summary=str(task_data.get("summary", ""))[:80],
                description=task_data.get("description"),
                parent_id=parent_id,
                priority=task_data.get("priority"),
                story_points=task_data.get("story_points"),
                sprint=task_data.get("sprint"),
                milestone=task_data.get("milestone"),
                labels=task_data.get("labels"),
                assigned_to=task_data.get("assigned_to"),
                status="pending",
            )
            task_objects.append(task)
            saved_ids.append(str(task_id))

        session.add_all(task_objects)
        await session.commit()

    return {"saved_count": len(saved_ids), "task_ids": saved_ids}


async def assign_task(
    database_url: str, task_id: str, user_email: str, role: str
) -> dict[str, Any]:
    """Assign a task to a user with a specified role.

    Args:
        database_url: Database connection URL.
        task_id: Task UUID string.
        user_email: User email address.
        role: Role for the assignment (dev|reviewer|qa|pm).

    Returns:
        Dictionary with assignment record data.
    """
    task_uuid = uuid.UUID(task_id)
    session_factory = _get_async_session(database_url)
    async with session_factory() as session:
        assignment = TaskAssignment(
            id=uuid.uuid4(),
            task_id=task_uuid,
            user_email=user_email,
            role=role,
        )
        session.add(assignment)
        await session.execute(
            update(Task).where(Task.id == task_uuid).values(assigned_to=user_email)
        )
        await session.commit()
        await session.refresh(assignment)
        return assignment.to_dict()


async def get_job_status(database_url: str, job_id: str) -> dict[str, Any]:
    """Retrieve the current status of a background job.

    Args:
        database_url: Database connection URL.
        job_id: Job UUID string.

    Returns:
        Dictionary with job status data.
    """
    job_uuid = uuid.UUID(job_id)
    session_factory = _get_async_session(database_url)
    async with session_factory() as session:
        result = await session.execute(select(Job).where(Job.id == job_uuid))
        job = result.scalar_one_or_none()
        if not job:
            return {"error": f"Job {job_id} not found", "status": "not_found"}
        return job.to_dict()


async def update_job_status(
    database_url: str,
    job_id: str,
    status: str,
    result: dict[str, Any] | None = None,
    error: str | None = None,
) -> dict[str, Any]:
    """Update the status of a background job.

    Args:
        database_url: Database connection URL.
        job_id: Job UUID string.
        status: New status (started|running|completed|failed).
        result: Optional result data to store.
        error: Optional error message to store.

    Returns:
        Dictionary with updated job data.
    """
    job_uuid = uuid.UUID(job_id)
    session_factory = _get_async_session(database_url)
    async with session_factory() as session:
        values: dict[str, Any] = {"status": status}
        if result is not None:
            values["result"] = result
        if error is not None:
            values["error"] = error
        await session.execute(update(Job).where(Job.id == job_uuid).values(**values))
        await session.commit()
        result_q = await session.execute(select(Job).where(Job.id == job_uuid))
        job = result_q.scalar_one_or_none()
        if not job:
            return {"error": f"Job {job_id} not found"}
        return job.to_dict()


async def create_job(database_url: str) -> dict[str, Any]:
    """Create a new background job record.

    Args:
        database_url: Database connection URL.

    Returns:
        Dictionary with new job data including job_id.
    """
    session_factory = _get_async_session(database_url)
    async with session_factory() as session:
        job = Job(id=uuid.uuid4(), status="started")
        session.add(job)
        await session.commit()
        await session.refresh(job)
        return job.to_dict()


async def get_planning_by_name(
    database_url: str, project_name: str
) -> dict[str, Any]:
    """Retrieve the latest planning record for a project.

    Args:
        database_url: Database connection URL.
        project_name: Name of the project.

    Returns:
        Dictionary with planning data, or empty dict if not found.
    """
    session_factory = _get_async_session(database_url)
    async with session_factory() as session:
        result = await session.execute(
            select(Planning)
            .where(Planning.project_name == project_name)
            .order_by(Planning.version.desc())
        )
        planning = result.scalars().first()
        if not planning:
            return {}
        return planning.to_dict()


async def get_failed_tasks(
    database_url: str, planning_id: str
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
