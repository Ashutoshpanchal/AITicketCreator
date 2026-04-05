"""Unit tests for clarify agent."""

from typing import Any
from unittest.mock import AsyncMock

import pytest


@pytest.mark.asyncio
async def test_max_five_questions_used(mock_model_router: AsyncMock) -> None:
    """The clarify agent should use at most 5 questions even if more are provided."""
    many_questions = [f"Question {i}?" for i in range(10)]

    mock_response: dict[str, Any] = {
        "enriched_brief": "Enriched brief with answers",
        "confidence": "high",
    }

    captured_user_messages: list[str] = []

    async def mock_chat_json(
        system_prompt: str,
        user_message: str,
        temperature: float = 0.2,
    ) -> dict[str, Any]:
        captured_user_messages.append(user_message)
        return mock_response

    mock_model_router.chat_json = mock_chat_json

    from mcp_server.tools.agent_tools import run_clarify_agent

    result = await run_clarify_agent(
        database_url="postgresql+asyncpg://test",
        model_router=mock_model_router,
        brief_doc="Short brief about a website",
        clarification_questions=many_questions,
    )

    assert result.get("enriched_brief") == "Enriched brief with answers"

    user_msg = captured_user_messages[0] if captured_user_messages else ""
    question_lines = [line for line in user_msg.split("\n") if line.strip().startswith("- ")]
    assert len(question_lines) <= 5, f"Expected max 5 questions, got {len(question_lines)}"


@pytest.mark.asyncio
async def test_enriched_brief_returned(mock_model_router: AsyncMock) -> None:
    """The enriched brief should be present in the result."""
    questions = ["What is the target market?", "What is the budget?"]
    original_brief = "Build a platform for managing tasks."
    enriched = "Build a SaaS platform for managing tasks, targeting small businesses with a $50k budget."

    mock_model_router.chat_json = AsyncMock(
        return_value={"enriched_brief": enriched, "confidence": "high"}
    )

    from mcp_server.tools.agent_tools import run_clarify_agent

    result = await run_clarify_agent(
        database_url="postgresql+asyncpg://test",
        model_router=mock_model_router,
        brief_doc=original_brief,
        clarification_questions=questions,
    )

    assert result.get("enriched_brief") == enriched
    assert len(result["enriched_brief"]) > len(original_brief)


@pytest.mark.asyncio
async def test_low_confidence_returned_when_info_missing(mock_model_router: AsyncMock) -> None:
    """If critical info is still missing after clarification, confidence should be 'low'."""
    questions = ["What features are required?"]
    original_brief = "Build something."

    mock_model_router.chat_json = AsyncMock(
        return_value={"enriched_brief": "Build something (no further details available).", "confidence": "low"}
    )

    from mcp_server.tools.agent_tools import run_clarify_agent

    result = await run_clarify_agent(
        database_url="postgresql+asyncpg://test",
        model_router=mock_model_router,
        brief_doc=original_brief,
        clarification_questions=questions,
    )

    assert result.get("confidence") == "low"


@pytest.mark.asyncio
async def test_missing_enriched_brief_defaults_to_original(mock_model_router: AsyncMock) -> None:
    """If the AI omits enriched_brief, the original brief should be used as fallback."""
    original_brief = "Build a platform."

    mock_model_router.chat_json = AsyncMock(return_value={"confidence": "medium"})

    from mcp_server.tools.agent_tools import run_clarify_agent

    result = await run_clarify_agent(
        database_url="postgresql+asyncpg://test",
        model_router=mock_model_router,
        brief_doc=original_brief,
        clarification_questions=["What stack?"],
    )

    assert result.get("enriched_brief") == original_brief
