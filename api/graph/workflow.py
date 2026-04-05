"""LangGraph workflow for the AI ticket creation pipeline."""

import logging
from typing import Any

from langgraph.graph import END, StateGraph

from api.graph.nodes.breakdown_node import breakdown_node
from api.graph.nodes.clarify_node import clarify_node
from api.graph.nodes.diff_node import diff_node
from api.graph.nodes.planner_node import planner_node
from api.graph.nodes.push_node import push_node
from api.graph.nodes.retry_node import retry_node
from api.graph.nodes.validator_node import validator_node
from api.graph.state import ProjectState

logger = logging.getLogger(__name__)

_MAX_VALIDATION_RETRIES = 3
_MAX_PUSH_RETRIES = 3


def _route_after_planner(state: ProjectState) -> str:
    """Decide next node after the planner.

    Args:
        state: Current workflow state.

    Returns:
        END for duplicates, 'clarify' if clarification needed, 'breakdown' otherwise.
    """
    if state.get("status") == "duplicate":
        return END
    if state.get("needs_clarification"):
        return "clarify"
    return "breakdown"


def _route_after_validator(state: ProjectState) -> str:
    """Decide next node after the validator.

    Args:
        state: Current workflow state.

    Returns:
        'breakdown' if errors remain and retries available, 'diff' otherwise.
    """
    errors = state.get("validation_errors") or []
    retry_count = state.get("retry_count", 0)
    if errors and retry_count < _MAX_VALIDATION_RETRIES:
        return "breakdown"
    return "diff"


def _route_after_diff(state: ProjectState) -> str:
    """Decide next node after the diff.

    Args:
        state: Current workflow state.

    Returns:
        END if no net new tasks, 'push' otherwise.
    """
    net_new = state.get("net_new_tasks") or []
    if not net_new:
        return END
    return "push"


def _route_after_push(state: ProjectState) -> str:
    """Decide next node after the push.

    Args:
        state: Current workflow state.

    Returns:
        'retry' if there are failed tasks, END otherwise.
    """
    failed = state.get("failed_tasks") or []
    if failed:
        return "retry"
    return END


def _route_after_retry(state: ProjectState) -> str:
    """Decide next node after retry.

    Args:
        state: Current workflow state.

    Returns:
        END if max retries reached or no failures remain, 'push' to re-attempt.
    """
    failed = state.get("failed_tasks") or []
    retry_count = state.get("retry_count", 0)
    if not failed or retry_count >= _MAX_PUSH_RETRIES:
        return END
    return "push"


def build_workflow() -> Any:
    """Build and compile the LangGraph workflow for the ticket creation pipeline.

    Pipeline flow:
        planner -> (duplicate?) -> END
                -> (needs_clarification?) -> clarify -> planner
                -> breakdown -> validator -> (errors?) -> breakdown (max 3x)
                -> diff -> (no net new?) -> END
                -> push -> (failed?) -> retry -> (max retries?) -> END
                                              -> push

    Code write/review/test is handled by standalone Claude Agent SDK agents
    (api/agents/code_writer.py, code_reviewer.py, code_tester.py) invoked
    outside this graph.

    Returns:
        Compiled LangGraph StateGraph ready for async invocation.
    """
    graph = StateGraph(ProjectState)

    graph.add_node("planner", planner_node)
    graph.add_node("clarify", clarify_node)
    graph.add_node("breakdown", breakdown_node)
    graph.add_node("validator", validator_node)
    graph.add_node("diff", diff_node)
    graph.add_node("push", push_node)
    graph.add_node("retry", retry_node)

    graph.set_entry_point("planner")

    graph.add_conditional_edges(
        "planner",
        _route_after_planner,
        {"clarify": "clarify", "breakdown": "breakdown", END: END},
    )
    graph.add_edge("clarify", "planner")
    graph.add_edge("breakdown", "validator")
    graph.add_conditional_edges(
        "validator",
        _route_after_validator,
        {"breakdown": "breakdown", "diff": "diff"},
    )
    graph.add_conditional_edges(
        "diff",
        _route_after_diff,
        {"push": "push", END: END},
    )
    graph.add_conditional_edges(
        "push",
        _route_after_push,
        {"retry": "retry", END: END},
    )
    graph.add_conditional_edges(
        "retry",
        _route_after_retry,
        {"push": "push", END: END},
    )

    return graph.compile()
