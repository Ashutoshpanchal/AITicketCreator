"""LangGraph state definition for the project planning workflow."""

from typing import Optional, TypedDict


class ProjectState(TypedDict):
    """Shared state passed between all nodes in the planning workflow.

    Attributes:
        project_name: Name of the project being planned.
        brief_doc: Raw project brief document text.
        planning_id: UUID of the created/found planning record.
        plan_json: Structured plan produced by the planner agent.
        needs_clarification: True if the brief is too vague for planning.
        clarification_questions: Questions to resolve brief ambiguities.
        tasks: Full list of tasks from the breakdown agent.
        net_new_tasks: Tasks not yet persisted in the database.
        validation_errors: List of validation errors from the validator agent.
        pushed_tasks: Tasks successfully pushed to the ticket provider.
        failed_tasks: Tasks that failed to push to the ticket provider.
        retry_count: Number of retry/re-run cycles performed.
        status: Current pipeline status string.
        job_id: UUID of the background job tracking this pipeline run.
    """

    project_name: str
    brief_doc: str
    planning_id: Optional[str]
    plan_json: Optional[dict]
    needs_clarification: Optional[bool]
    clarification_questions: Optional[list]
    tasks: Optional[list]
    net_new_tasks: Optional[list]
    validation_errors: Optional[list]
    pushed_tasks: Optional[list]
    failed_tasks: Optional[list]
    retry_count: int
    status: str
    job_id: Optional[str]
