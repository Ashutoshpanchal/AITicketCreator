"""Pytest configuration and shared fixtures."""

from typing import Any
from unittest.mock import AsyncMock

import pytest


@pytest.fixture
def sample_brief() -> str:
    """Return a sample project brief with sufficient word count for planning."""
    return (
        "Build a modern e-commerce platform with user authentication, product catalog, "
        "shopping cart, payment processing, order management, email notifications, "
        "and admin dashboard."
    )


@pytest.fixture
def mock_mcp_client() -> AsyncMock:
    """Return a mock MCP client with a default successful call_tool response."""
    client = AsyncMock()
    client.call_tool = AsyncMock(return_value={"status": "ok"})
    return client


@pytest.fixture
def sample_plan_json() -> dict[str, Any]:
    """Return a sample plan_json structure matching the planner agent output."""
    return {
        "project_name": "E-Commerce Platform",
        "objective": "Build a modern e-commerce platform",
        "scope": {"in": ["auth", "catalog"], "out": ["mobile app"]},
        "features": ["User Authentication", "Product Catalog"],
        "NFRs": [
            {
                "category": "Performance",
                "target": "< 200ms",
                "validation_method": "load test",
            }
        ],
        "tech_stack": ["Python", "FastAPI", "PostgreSQL"],
        "risks": ["Payment integration complexity"],
        "milestones": ["MVP", "Beta", "Launch"],
    }


@pytest.fixture
def sample_tasks() -> list[dict[str, Any]]:
    """Return a minimal valid Epic -> Story -> Task hierarchy for testing."""
    return [
        {
            "id": "epic-1",
            "type": "Epic",
            "summary": "User Authentication System",
            "milestone": "MVP",
            "parent_id": None,
            "story_points": 8,
            "priority": "High",
        },
        {
            "id": "story-1",
            "type": "Story",
            "summary": "User Registration and Login",
            "parent_id": "epic-1",
            "story_points": 5,
            "priority": "High",
            "acceptance_criteria": ["User can register", "User can login"],
        },
        {
            "id": "task-1",
            "type": "Task",
            "summary": "Implement JWT authentication",
            "parent_id": "story-1",
            "story_points": 3,
            "priority": "High",
        },
    ]


@pytest.fixture
def mock_model_router() -> AsyncMock:
    """Return a mock ModelRouter with default chat_json behaviour."""
    router = AsyncMock()
    router.chat_json = AsyncMock(return_value={})
    return router
