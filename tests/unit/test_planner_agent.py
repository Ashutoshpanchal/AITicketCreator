"""Unit tests for planner agent."""

from typing import Any
from unittest.mock import AsyncMock

import pytest


@pytest.mark.asyncio
async def test_valid_brief_returns_plan_json(sample_brief: str, mock_model_router: AsyncMock) -> None:
    """A sufficiently long brief should produce a plan_json with all required fields."""
    mock_plan: dict[str, Any] = {
        "project_name": "E-Commerce Platform",
        "objective": "Build a modern e-commerce platform",
        "scope": {"in": ["auth"], "out": ["mobile"]},
        "features": ["Auth", "Cart"],
        "NFRs": [{"category": "Performance", "target": "< 200ms", "validation_method": "load test"}],
        "tech_stack": ["Python", "FastAPI"],
        "risks": ["Payment complexity"],
        "milestones": ["MVP", "Launch"],
    }
    mock_model_router.chat_json = AsyncMock(return_value=mock_plan)

    from mcp_server.tools.agent_tools import run_planner_agent

    result = await run_planner_agent(
        database_url="postgresql+asyncpg://test",
        model_router=mock_model_router,
        brief_doc=sample_brief,
    )

    assert result.get("needs_clarification") is not True
    assert "project_name" in result
    assert "objective" in result
    assert "features" in result


@pytest.mark.asyncio
async def test_short_brief_triggers_clarification(mock_model_router: AsyncMock) -> None:
    """A brief with fewer than 15 words should trigger needs_clarification=True."""
    short_brief = "Build a website"  # 3 words

    mock_clarify: dict[str, Any] = {
        "needs_clarification": True,
        "clarification_questions": ["What is the target audience?", "What features are required?"],
    }
    mock_model_router.chat_json = AsyncMock(return_value=mock_clarify)

    from mcp_server.tools.agent_tools import run_planner_agent

    result = await run_planner_agent(
        database_url="postgresql+asyncpg://test",
        model_router=mock_model_router,
        brief_doc=short_brief,
    )

    assert result.get("needs_clarification") is True
    assert isinstance(result.get("clarification_questions"), list)
    assert len(result["clarification_questions"]) > 0


@pytest.mark.asyncio
async def test_plan_fields_all_present(sample_brief: str, mock_model_router: AsyncMock) -> None:
    """All required plan fields must be present in the returned plan_json."""
    required_fields = [
        "project_name",
        "objective",
        "scope",
        "features",
        "NFRs",
        "tech_stack",
        "risks",
        "milestones",
    ]
    mock_plan: dict[str, Any] = {
        field: [] if field != "objective" and field != "project_name" else "test"
        for field in required_fields
    }
    mock_plan["scope"] = {"in": [], "out": []}
    mock_model_router.chat_json = AsyncMock(return_value=mock_plan)

    from mcp_server.tools.agent_tools import run_planner_agent

    result = await run_planner_agent(
        database_url="postgresql+asyncpg://test",
        model_router=mock_model_router,
        brief_doc=sample_brief,
    )

    for field in required_fields:
        assert field in result, f"Missing required field: {field}"


@pytest.mark.asyncio
async def test_boundary_brief_15_words(mock_model_router: AsyncMock) -> None:
    """A brief with exactly 15 words should call the planner (not clarify)."""
    fifteen_word_brief = (
        "Build a modern e-commerce platform with user authentication product catalog and shopping cart"
    )
    assert len(fifteen_word_brief.split()) == 15

    mock_plan: dict[str, Any] = {
        "project_name": "Test",
        "objective": "Build platform",
        "scope": {"in": [], "out": []},
        "features": [],
        "NFRs": [],
        "tech_stack": [],
        "risks": [],
        "milestones": [],
    }
    mock_model_router.chat_json = AsyncMock(return_value=mock_plan)

    from mcp_server.tools.agent_tools import run_planner_agent

    result = await run_planner_agent(
        database_url="postgresql+asyncpg://test",
        model_router=mock_model_router,
        brief_doc=fifteen_word_brief,
    )

    assert result.get("needs_clarification") is not True
