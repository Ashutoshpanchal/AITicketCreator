"""Agent tools for MCP Server - AI agent operations using LLM router."""

import json
import logging
from typing import Any

from models.router import ModelRouter

from mcp_server.tools.db_tools import (
    check_duplicate,
    create_planning,
    get_task_diff,
    save_tasks,
)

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

_CLARIFY_SYSTEM = """You are a business analyst. You have a project brief and a list of
clarification questions with answers. Enrich the original brief by incorporating the answers.

Return JSON:
{
  "enriched_brief": "full enriched brief text",
  "confidence": "high" | "medium" | "low"
}

Set confidence to "low" if critical information is still missing after clarification.
Respond ONLY with valid JSON."""


async def _call_model(
    model_router: ModelRouter,
    system_prompt: str,
    user_message: str,
    temperature: float = 0.2,
) -> dict[str, Any]:
    """Route chat-json call through the configured model router.

    Args:
        model_router: ModelRouter instance (chooses correct backend).
        system_prompt: System prompt for the assistant.
        user_message: User message content.
        temperature: Sampling temperature (lower = more deterministic).

    Returns:
        Parsed JSON response as dictionary.

    Raises:
        ValueError: If the response cannot be parsed as JSON.
    """
    return await model_router.chat_json(
        system_prompt, user_message, temperature,
    )


async def run_planner_agent(
    database_url: str,
    model_router: ModelRouter,
    brief_doc: str,
) -> dict[str, Any]:
    """Analyze a project brief and produce a structured project plan.

    If the brief contains fewer than 15 words, returns a clarification request
    instead of a plan.

    Args:
        database_url: Database connection URL (unused here, kept for interface consistency).
        model_router: Router for LLM backend calls.
        brief_doc: Project brief document text.

    Returns:
        Dictionary with plan_json fields, or {needs_clarification, clarification_questions}.
    """
    word_count = len(brief_doc.split())
    if word_count < 15:
        logger.info("Brief too short (%d words), requesting clarification.", word_count)
        return await _call_model(
            model_router,
            """You are a business analyst. The project brief is too short to plan.
Generate up to 5 clarifying questions that would help understand the project.
Return JSON: {"needs_clarification": true, "clarification_questions": ["q1", "q2", ...]}""",
            f"Brief: {brief_doc}",
        )

    logger.info("Running planner agent on brief (%d words).", word_count)
    plan = await _call_model(
        model_router,
        _PLANNER_SYSTEM,
        f"Project Brief:\n{brief_doc}",
    )
    # Ensure all required fields exist with defaults
    for field in _PLAN_FIELDS:
        if field not in plan:
            plan[field] = [] if field in ("features", "NFRs", "tech_stack", "risks", "milestones") else ""
    return plan


async def run_breakdown_agent(
    database_url: str,
    model_router: ModelRouter,
    planning_id: str,
    plan_json: dict[str, Any],
) -> dict[str, Any]:
    """Break a project plan into Epic/Story/Task hierarchy.

    Args:
        database_url: Database connection URL.
        model_router: Router for LLM backend calls.
        planning_id: Planning record UUID string.
        plan_json: Structured project plan from run_planner_agent.

    Returns:
        Dictionary with "tasks" list containing the full hierarchy.
    """
    logger.info("Running breakdown agent for planning_id=%s.", planning_id)
    result = await _call_model(
        model_router,
        _BREAKDOWN_SYSTEM,
        f"Project Plan:\n{json.dumps(plan_json, indent=2)}",
    )
    tasks = result.get("tasks", [])
    return {"tasks": tasks, "planning_id": planning_id}


async def run_validator_agent(
    database_url: str,
    model_router: ModelRouter,
    planning_id: str,
) -> dict[str, Any]:
    """Fetch tasks from the DB and validate them for correctness.

    Args:
        database_url: Database connection URL.
        model_router: Router for LLM backend calls.
        planning_id: Planning record UUID string.

    Returns:
        Dictionary with "validation_errors" list.
    """
    logger.info("Running validator agent for planning_id=%s.", planning_id)
    diff_result = await get_task_diff(database_url, planning_id)
    existing_tasks = diff_result.get("existing_tasks", [])

    if not existing_tasks:
        return {"validation_errors": [], "planning_id": planning_id}

    result = await _call_model(
        model_router,
        _VALIDATOR_SYSTEM,
        f"Tasks to validate:\n{json.dumps(existing_tasks, indent=2)}",
    )
    errors = result.get("validation_errors", [])
    return {"validation_errors": errors, "planning_id": planning_id}


async def run_clarify_agent(
    database_url: str,
    model_router: ModelRouter,
    brief_doc: str,
    clarification_questions: list[str],
) -> dict[str, Any]:
    """Enrich a project brief with answers to clarification questions.

    Generates up to 5 questions and enriches the brief accordingly.

    Args:
        database_url: Database connection URL (unused, kept for interface consistency).
        model_router: Router for LLM backend calls.
        brief_doc: Original project brief text.
        clarification_questions: List of clarification questions to answer.

    Returns:
        Dictionary with "enriched_brief" and "confidence" fields.
    """
    logger.info("Running clarify agent.")
    # Limit to max 5 questions
    limited_questions = clarification_questions[:5]

    user_message = (
        f"Original Brief:\n{brief_doc}\n\n"
        f"Clarification Questions:\n"
        + "\n".join(f"- {q}" for q in limited_questions)
    )
    result = await _call_model(
        model_router,
        _CLARIFY_SYSTEM,
        user_message,
    )
    if "enriched_brief" not in result:
        result["enriched_brief"] = brief_doc
    if "confidence" not in result:
        result["confidence"] = "low"
    return result


async def run_planning_pipeline(
    database_url: str,
    model_router: ModelRouter,
    project_name: str,
    brief_doc: str,
) -> dict[str, Any]:
    """Orchestrate the full planning pipeline: check -> create -> plan -> breakdown -> validate.

    Steps:
    1. Check for duplicate brief
    2. Create planning record
    3. Run planner agent
    4. Run breakdown agent
    5. Run validator agent

    Args:
        database_url: Database connection URL.
        model_router: Router for LLM backend calls.
        project_name: Name of the project.
        brief_doc: Project brief document text.

    Returns:
        Dictionary with planning_id, plan_json, tasks, validation_errors, status.
    """
    logger.info("Starting planning pipeline for project '%s'.", project_name)

    # Step 1: Check duplicate
    dup_result = await check_duplicate(database_url, brief_doc)
    if dup_result.get("exists"):
        planning_id = dup_result["planning_id"]
        logger.info("Duplicate brief found, reusing planning_id=%s.", planning_id)
        diff = await get_task_diff(database_url, planning_id)
        return {
            "planning_id": planning_id,
            "plan_json": None,
            "tasks": diff.get("existing_tasks", []),
            "validation_errors": [],
            "status": "duplicate",
        }

    # Step 2: Create planning record
    planning = await create_planning(database_url, project_name, brief_doc)
    planning_id = planning["id"]
    logger.info("Created planning record id=%s.", planning_id)

    # Step 3: Run planner agent
    plan_result = await run_planner_agent(
        database_url, model_router, brief_doc,
    )
    if plan_result.get("needs_clarification"):
        return {
            "planning_id": planning_id,
            "plan_json": None,
            "tasks": [],
            "validation_errors": [],
            "status": "needs_clarification",
            "clarification_questions": plan_result.get("clarification_questions", []),
        }

    plan_json = plan_result

    # Step 4: Run breakdown agent
    breakdown_result = await run_breakdown_agent(
        database_url, model_router, planning_id, plan_json,
    )
    tasks = breakdown_result.get("tasks", [])

    # Save tasks to DB
    if tasks:
        await save_tasks(database_url, planning_id, tasks)

    # Step 5: Run validator agent
    validation_result = await run_validator_agent(
        database_url, model_router, planning_id,
    )
    validation_errors = validation_result.get("validation_errors", [])

    return {
        "planning_id": planning_id,
        "plan_json": plan_json,
        "tasks": tasks,
        "validation_errors": validation_errors,
        "status": "completed" if not validation_errors else "completed_with_errors",
    }
