"""Clarify agent — enriches a brief with answers to clarification questions."""

import logging
from typing import Any

from api.agents.llm import call_llm

logger = logging.getLogger(__name__)

_CLARIFY_SYSTEM = """You are a business analyst. You have a project brief and a list of
clarification questions. Enrich the original brief by incorporating detailed answers
to each question as if you are expanding the brief with the missing context.

Return JSON:
{
  "enriched_brief": "full enriched brief text",
  "confidence": "high" | "medium" | "low"
}

Set confidence to "low" if critical information is still missing.
Respond ONLY with valid JSON."""


async def run_clarify_agent(
    brief_doc: str,
    clarification_questions: list[str],
) -> dict[str, Any]:
    """Enrich a project brief by incorporating answers to clarification questions.

    Args:
        brief_doc: Original project brief text.
        clarification_questions: List of clarification questions to answer.

    Returns:
        Dictionary with 'enriched_brief' and 'confidence' fields.
    """
    logger.info("Running clarify agent.")
    limited_questions = clarification_questions[:5]

    user_message = (
        f"Original Brief:\n{brief_doc}\n\n"
        "Clarification Questions:\n"
        + "\n".join(f"- {q}" for q in limited_questions)
    )
    result = await call_llm(_CLARIFY_SYSTEM, user_message)
    if "enriched_brief" not in result:
        result["enriched_brief"] = brief_doc
    if "confidence" not in result:
        result["confidence"] = "low"
    return result
