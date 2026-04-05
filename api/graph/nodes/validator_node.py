"""Validator node — validates tasks for correctness."""

import logging

from api.agents.validator import run_validator_agent
from api.graph.state import ProjectState

logger = logging.getLogger(__name__)


async def validator_node(state: ProjectState) -> ProjectState:
    """Validate tasks in state for structural correctness.

    Args:
        state: Current workflow state.

    Returns:
        Updated workflow state with validation_errors list populated.
    """
    logger.info("Executing validator_node for planning_id=%s.", state.get("planning_id"))

    result = await run_validator_agent(
        planning_id=state["planning_id"],  # type: ignore[arg-type]
        tasks=state.get("tasks") or [],
    )

    validation_errors = result.get("validation_errors", [])
    logger.info("Validator found %d errors.", len(validation_errors))

    return {
        **state,  # type: ignore[misc]
        "validation_errors": validation_errors,
        "status": "validated" if not validation_errors else "validation_failed",
    }
