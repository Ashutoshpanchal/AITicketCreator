"""MCP Server - exposes tools via SSE transport on port 8001."""

import logging
from typing import Any

import uvicorn
from mcp.server.fastmcp import FastMCP
from starlette.routing import Mount, Route

from models.router import ModelRouter
from mcp_server.config import get_mcp_settings


def _get_model_router() -> ModelRouter:
    """Build a ModelRouter from current MCP settings."""
    settings = get_mcp_settings()
    return ModelRouter(
        api_key=settings.llm_api_key,
        model_name=settings.llm_model_name,
        base_url=settings.llm_base_url,
    )



from mcp_server.tools.agent_tools import (
    run_breakdown_agent,
    run_clarify_agent,
    run_planner_agent,
    run_planning_pipeline,
    run_validator_agent,
)
from mcp_server.tools.db_tools import (
    assign_task,
    check_duplicate,
    create_job,
    create_planning,
    get_job_status,
    get_task_diff,
    save_tasks,
    update_job_status,
)
from mcp_server.tools.ticket_tools import (
    get_failed_pushes,
    push_to_provider,
    retry_failed_pushes,
)

logger = logging.getLogger(__name__)

mcp = FastMCP("AITicketCreator MCP Server")


# ---------------------------------------------------------------------------
# DB Tools
# ---------------------------------------------------------------------------


@mcp.tool()
async def tool_check_duplicate(brief_doc: str) -> dict[str, Any]:
    """Check if a planning with the same brief already exists in the database."""
    settings = get_mcp_settings()
    return await check_duplicate(settings.database_url, brief_doc)


@mcp.tool()
async def tool_create_planning(project_name: str, brief_doc: str) -> dict[str, Any]:
    """Create a new planning record."""
    settings = get_mcp_settings()
    return await create_planning(settings.database_url, project_name, brief_doc)


@mcp.tool()
async def tool_get_task_diff(planning_id: str) -> dict[str, Any]:
    """Get existing tasks vs planned tasks for a planning."""
    settings = get_mcp_settings()
    return await get_task_diff(settings.database_url, planning_id)


@mcp.tool()
async def tool_save_tasks(
    planning_id: str, tasks: list[dict[str, Any]]
) -> dict[str, Any]:
    """Save a list of tasks for a planning to the database."""
    settings = get_mcp_settings()
    return await save_tasks(settings.database_url, planning_id, tasks)


@mcp.tool()
async def tool_assign_task(
    task_id: str, user_email: str, role: str
) -> dict[str, Any]:
    """Assign a task to a user with a role."""
    settings = get_mcp_settings()
    return await assign_task(settings.database_url, task_id, user_email, role)


@mcp.tool()
async def tool_get_job_status(job_id: str) -> dict[str, Any]:
    """Get the status of a background job."""
    settings = get_mcp_settings()
    return await get_job_status(settings.database_url, job_id)


@mcp.tool()
async def tool_update_job_status(
    job_id: str,
    status: str,
    result: dict[str, Any] | None = None,
    error: str | None = None,
) -> dict[str, Any]:
    """Update the status of a background job."""
    settings = get_mcp_settings()
    return await update_job_status(settings.database_url, job_id, status, result, error)


@mcp.tool()
async def tool_create_job() -> dict[str, Any]:
    """Create a new background job record."""
    settings = get_mcp_settings()
    return await create_job(settings.database_url)


# ---------------------------------------------------------------------------
# Agent Tools
# ---------------------------------------------------------------------------


@mcp.tool()
async def run_planner_agent_tool(
    brief_doc: str,
) -> dict[str, Any]:
    """Analyze a project brief and produce a structured plan."""
    settings = get_mcp_settings()
    model_router = _get_model_router()
    return await run_planner_agent(
        settings.database_url,
        model_router,
        brief_doc,
    )


@mcp.tool()
async def run_breakdown_agent_tool(
    planning_id: str,
    plan_json: dict[str, Any],
) -> dict[str, Any]:
    """Break a plan into Epic/Story/Task hierarchy."""
    settings = get_mcp_settings()
    model_router = _get_model_router()
    return await run_breakdown_agent(
        settings.database_url,
        model_router,
        planning_id,
        plan_json,
    )


@mcp.tool()
async def run_validator_agent_tool(
    planning_id: str,
) -> dict[str, Any]:
    """Validate tasks in the DB for a planning."""
    settings = get_mcp_settings()
    model_router = _get_model_router()
    return await run_validator_agent(
        settings.database_url,
        model_router,
        planning_id,
    )


@mcp.tool()
async def run_clarify_agent_tool(
    brief_doc: str,
    clarification_questions: list[str],
) -> dict[str, Any]:
    """Enrich a brief with clarification question answers."""
    settings = get_mcp_settings()
    model_router = _get_model_router()
    return await run_clarify_agent(
        settings.database_url,
        model_router,
        brief_doc,
        clarification_questions,
    )


@mcp.tool()
async def run_planning_pipeline_tool(
    project_name: str,
    brief_doc: str,
) -> dict[str, Any]:
    """Run the full planning pipeline end-to-end."""
    settings = get_mcp_settings()
    model_router = _get_model_router()
    return await run_planning_pipeline(
        settings.database_url,
        model_router,
        project_name,
        brief_doc,
    )


# ---------------------------------------------------------------------------
# Ticket Tools
# ---------------------------------------------------------------------------


@mcp.tool()
async def push_to_provider_tool(
    settings_dict: dict[str, Any],
    planning_id: str,
) -> dict[str, Any]:
    """Push pending tasks for a planning to the ticket provider."""
    mcp_settings = get_mcp_settings()
    return await push_to_provider(mcp_settings.database_url, settings_dict, planning_id)


@mcp.tool()
async def get_failed_pushes_tool(planning_id: str) -> list[dict[str, Any]]:
    """Get tasks with status='failed' for a planning."""
    settings = get_mcp_settings()
    return await get_failed_pushes(settings.database_url, planning_id)


@mcp.tool()
async def retry_failed_pushes_tool(
    settings_dict: dict[str, Any],
    planning_id: str,
) -> dict[str, Any]:
    """Retry failed task pushes with exponential backoff."""
    mcp_settings = get_mcp_settings()
    return await retry_failed_pushes(
        mcp_settings.database_url, settings_dict, planning_id
    )


# ---------------------------------------------------------------------------
# Health check
# ---------------------------------------------------------------------------


@mcp.tool()
async def health_check() -> dict[str, str]:
    """Check if the MCP server is healthy."""
    return {"status": "ok", "service": "AITicketCreator MCP Server"}


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    mcp.run()
