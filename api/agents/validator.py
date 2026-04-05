"""Validator agent — validates tasks for structural correctness."""

import json
import logging
from typing import Any

from api.agents.llm import call_llm

logger = logging.getLogger(__name__)

_VALIDATOR_SYSTEM = """You are a QA engineer validating a task list. Check for:
1. Empty or missing summary fields
2. Duplicate task summaries
3. Tasks with missing parent references (Tasks/Stories must have valid parent_id)
4. story_points not in [1, 3, 5, 8, 13]
5. Circular blocked_by dependencies
6. Stories with more than 5 child tasks
7. Epics without milestone

Return JSON: {"validation_errors": [{"task_id": "...", "error": "..."}]}
If no errors, return {"validation_errors": []}
Respond ONLY with valid JSON."""


async def run_validator_agent(
    planning_id: str,
    tasks: list[dict[str, Any]],
) -> dict[str, Any]:
    """Validate a list of tasks for correctness.

    Args:
        planning_id: Planning record UUID string.
        tasks: List of task dictionaries to validate.

    Returns:
        Dictionary with 'validation_errors' list and 'planning_id'.
    """
    logger.info("Running validator agent for planning_id=%s.", planning_id)
    if not tasks:
        return {"validation_errors": [], "planning_id": planning_id}

    result = await call_llm(
        _VALIDATOR_SYSTEM,
        f"Tasks to validate:\n{json.dumps(tasks, indent=2)}",
    )
    errors = result.get("validation_errors", [])
    return {"validation_errors": errors, "planning_id": planning_id}
