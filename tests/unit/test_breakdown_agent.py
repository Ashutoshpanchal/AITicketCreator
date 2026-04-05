"""Unit tests for breakdown agent."""

from typing import Any
from unittest.mock import AsyncMock

import pytest


def _make_tasks() -> list[dict[str, Any]]:
    """Build a sample task hierarchy for breakdown tests."""
    return [
        {
            "id": "epic-1",
            "type": "Epic",
            "summary": "User Authentication",
            "milestone": "MVP",
            "parent_id": None,
            "story_points": 8,
            "priority": "High",
        },
        {
            "id": "story-1",
            "type": "Story",
            "summary": "Login and Registration",
            "parent_id": "epic-1",
            "story_points": 5,
            "priority": "High",
            "acceptance_criteria": ["User can login", "User can register"],
        },
        {
            "id": "task-1",
            "type": "Task",
            "summary": "Implement JWT",
            "parent_id": "story-1",
            "story_points": 3,
            "priority": "High",
        },
        {
            "id": "task-2",
            "type": "Task",
            "summary": "Password hashing",
            "parent_id": "story-1",
            "story_points": 2,
            "priority": "Medium",
        },
    ]


@pytest.mark.asyncio
async def test_epic_milestone(sample_plan_json: dict[str, Any], mock_model_router: AsyncMock) -> None:
    """Every Epic in the breakdown must have a milestone field."""
    tasks = _make_tasks()
    mock_model_router.chat_json = AsyncMock(return_value={"tasks": tasks})

    from mcp_server.tools.agent_tools import run_breakdown_agent

    result = await run_breakdown_agent(
        database_url="postgresql+asyncpg://test",
        model_router=mock_model_router,
        planning_id="00000000-0000-0000-0000-000000000001",
        plan_json=sample_plan_json,
    )

    epics = [t for t in result["tasks"] if t["type"] == "Epic"]
    assert epics, "Should have at least one Epic"
    for epic in epics:
        assert epic.get("milestone"), f"Epic '{epic['summary']}' is missing milestone"


@pytest.mark.asyncio
async def test_story_acceptance_criteria(sample_plan_json: dict[str, Any], mock_model_router: AsyncMock) -> None:
    """Every Story must have a non-empty acceptance_criteria list."""
    tasks = _make_tasks()
    mock_model_router.chat_json = AsyncMock(return_value={"tasks": tasks})

    from mcp_server.tools.agent_tools import run_breakdown_agent

    result = await run_breakdown_agent(
        database_url="postgresql+asyncpg://test",
        model_router=mock_model_router,
        planning_id="00000000-0000-0000-0000-000000000001",
        plan_json=sample_plan_json,
    )

    stories = [t for t in result["tasks"] if t["type"] == "Story"]
    assert stories, "Should have at least one Story"
    for story in stories:
        criteria = story.get("acceptance_criteria")
        assert criteria and len(criteria) > 0, (
            f"Story '{story['summary']}' is missing acceptance_criteria"
        )


@pytest.mark.asyncio
async def test_max_tasks_per_story(sample_plan_json: dict[str, Any], mock_model_router: AsyncMock) -> None:
    """No Story should have more than 5 child Tasks."""
    tasks: list[dict[str, Any]] = [
        {
            "id": "epic-1",
            "type": "Epic",
            "summary": "Epic One",
            "milestone": "MVP",
            "parent_id": None,
            "story_points": 8,
            "priority": "High",
        },
        {
            "id": "story-1",
            "type": "Story",
            "summary": "Story One",
            "parent_id": "epic-1",
            "story_points": 5,
            "priority": "High",
            "acceptance_criteria": ["AC1"],
        },
    ]
    for i in range(1, 6):
        tasks.append({
            "id": f"task-{i}",
            "type": "Task",
            "summary": f"Task {i}",
            "parent_id": "story-1",
            "story_points": 1,
            "priority": "Medium",
        })

    mock_model_router.chat_json = AsyncMock(return_value={"tasks": tasks})

    from mcp_server.tools.agent_tools import run_breakdown_agent

    result = await run_breakdown_agent(
        database_url="postgresql+asyncpg://test",
        model_router=mock_model_router,
        planning_id="00000000-0000-0000-0000-000000000001",
        plan_json=sample_plan_json,
    )

    story_id_to_task_count: dict[str, int] = {}
    for t in result["tasks"]:
        if t["type"] == "Task" and t.get("parent_id"):
            pid = str(t["parent_id"])
            story_id_to_task_count[pid] = story_id_to_task_count.get(pid, 0) + 1

    for story_id, count in story_id_to_task_count.items():
        assert count <= 5, f"Story {story_id} has {count} tasks (max 5)"


@pytest.mark.asyncio
async def test_no_duplicate_summary(sample_plan_json: dict[str, Any], mock_model_router: AsyncMock) -> None:
    """The task list should not contain duplicate summaries."""
    tasks = _make_tasks()
    mock_model_router.chat_json = AsyncMock(return_value={"tasks": tasks})

    from mcp_server.tools.agent_tools import run_breakdown_agent

    result = await run_breakdown_agent(
        database_url="postgresql+asyncpg://test",
        model_router=mock_model_router,
        planning_id="00000000-0000-0000-0000-000000000001",
        plan_json=sample_plan_json,
    )

    summaries = [t["summary"] for t in result["tasks"]]
    assert len(summaries) == len(set(summaries)), "Found duplicate task summaries"
