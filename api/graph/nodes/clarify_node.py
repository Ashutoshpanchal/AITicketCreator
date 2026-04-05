"""Clarify node — enriches brief with clarification answers."""

import logging

from api.agents.clarify import run_clarify_agent
from api.graph.state import ProjectState

logger = logging.getLogger(__name__)


async def clarify_node(state: ProjectState) -> ProjectState:
    """Enrich the project brief by answering clarification questions.

    Calls the clarify agent with the current brief and questions.
    Resets needs_clarification so the planner can re-run.

    Args:
        state: Current workflow state.

    Returns:
        Updated workflow state with enriched brief_doc and needs_clarification=False.
    """
    logger.info("Executing clarify_node for project '%s'.", state.get("project_name"))

    result = await run_clarify_agent(
        brief_doc=state["brief_doc"],
        clarification_questions=state.get("clarification_questions") or [],
    )

    enriched_brief = result.get("enriched_brief", state["brief_doc"])
    confidence = result.get("confidence", "low")
    logger.info(
        "Clarify complete. Confidence=%s, brief length %d -> %d.",
        confidence,
        len(state["brief_doc"]),
        len(enriched_brief),
    )

    return {
        **state,  # type: ignore[misc]
        "brief_doc": enriched_brief,
        "needs_clarification": False,
        "clarification_questions": [],
        "status": "clarified",
    }
