"""Planner agent — analyzes a project brief and produces a structured plan."""

import logging
from typing import Any

from api.agents.llm import call_llm

logger = logging.getLogger(__name__)

_PLAN_FIELDS = [
    "project_name",
    "objective",
    "scope",
    "features",
    "NFRs",
    "tech_stack",
    "risks",
    "milestones",
]

_PLANNER_SYSTEM = """You are a senior technical project manager. Analyze the project brief and
produce a structured project plan in JSON format with the following fields:
- project_name (string)
- objective (string: one-sentence goal)
- scope: {in: [list of items in scope], out: [list of items out of scope]}
- features (list of feature names)
- NFRs (list of {category, target, validation_method})
- tech_stack (list of technologies)
- risks (list of risk descriptions)
- milestones (list of milestone names)

Respond ONLY with valid JSON. No markdown, no explanation."""

_CLARIFY_TRIGGER_SYSTEM = """You are a business analyst. The project brief is too short to plan.
Generate up to 5 clarifying questions that would help understand the project.
Return JSON: {"needs_clarification": true, "clarification_questions": ["q1", "q2", ...]}
Respond ONLY with valid JSON."""


async def run_planner_agent(brief_doc: str) -> dict[str, Any]:
    """Analyze a project brief and produce a structured project plan.

    If the brief contains fewer than 15 words, returns a clarification
    request instead of a plan.

    Args:
        brief_doc: Project brief document text.

    Returns:
        Dictionary with plan fields, or {needs_clarification, clarification_questions}.
    """
    word_count = len(brief_doc.split())
    if word_count < 15:
        logger.info("Brief too short (%d words), requesting clarification.", word_count)
        return await call_llm(
            _CLARIFY_TRIGGER_SYSTEM,
            f"Brief: {brief_doc}",
        )

    logger.info("Running planner agent on brief (%d words).", word_count)
    plan = await call_llm(
        _PLANNER_SYSTEM,
        f"Project Brief:\n{brief_doc}",
    )
    for field in _PLAN_FIELDS:
        if field not in plan:
            plan[field] = (
                [] if field in ("features", "NFRs", "tech_stack", "risks", "milestones")
                else ""
            )
    return plan
