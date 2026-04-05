"""Breakdown agent — decomposes a plan into Epic/Story/Task hierarchy."""

import json
import logging
from typing import Any

from api.agents.llm import call_llm

logger = logging.getLogger(__name__)

_BREAKDOWN_SYSTEM = """You are a senior engineering lead. Break the given project plan into a
structured task list following Epic -> Story -> Task hierarchy.

Rules:
- Maximum 5 tasks per story
- story_points must be one of [1, 3, 5, 8, 13]
- Every Story must have acceptance_criteria (list of strings)
- Every Task must have a parent_id referencing a Story
- Every Epic must have a milestone field matching one of the plan milestones
- Assign priority: High | Medium | Low

Return a JSON object with key "tasks" containing the list. Each task has:
id, type (Epic|Story|Task), summary, description, parent_id, priority,
story_points, sprint, milestone, labels, acceptance_criteria (stories only)

Respond ONLY with valid JSON."""


async def run_breakdown_agent(
    planning_id: str,
    plan_json: dict[str, Any],
) -> dict[str, Any]:
    """Break a project plan into Epic/Story/Task hierarchy.

    Args:
        planning_id: Planning record UUID string.
        plan_json: Structured project plan from run_planner_agent.

    Returns:
        Dictionary with 'tasks' list and 'planning_id'.
    """
    logger.info("Running breakdown agent for planning_id=%s.", planning_id)
    result = await call_llm(
        _BREAKDOWN_SYSTEM,
        f"Project Plan:\n{json.dumps(plan_json, indent=2)}",
    )
    tasks = result.get("tasks", [])
    return {"tasks": tasks, "planning_id": planning_id}
