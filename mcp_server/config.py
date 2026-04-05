"""Pydantic Settings configuration for the MCP Server."""

from functools import lru_cache

from pydantic_settings import BaseSettings


class MCPSettings(BaseSettings):
    """MCP Server settings loaded from environment variables."""

    # Provider selection
    ticket_provider: str = "goodday"  # goodday|jira|linear

    # GoodDay
    goodday_api_key: str = ""
    goodday_project_id: str = ""

    # Jira
    jira_api_key: str = ""
    jira_base_url: str = ""
    jira_project_key: str = ""

    # Linear
    linear_api_key: str = ""
    linear_team_id: str = ""

    # Database
    database_url: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/aiticketcreator"

    # MCP Server binding
    mcp_host: str = "0.0.0.0"
    mcp_port: int = 8001

    # Langfuse observability
    langfuse_public_key: str = ""
    langfuse_secret_key: str = ""
    langfuse_host: str = "http://langfuse:3000"

    # LLM (any OpenAI-compatible endpoint — OpenAI, NVIDIA, etc.)
    llm_api_key: str = ""
    llm_base_url: str = "https://api.openai.com/v1"
    llm_model_name: str = "gpt-4o-mini"

    # App settings
    app_name: str = "AITicketCreator MCP Server"
    app_version: str = "1.0.0"
    projects_dir: str = "/app/projects"

    model_config = {"env_file": ".env", "case_sensitive": False, "extra": "ignore"}


@lru_cache
def get_mcp_settings() -> MCPSettings:
    """Return cached MCPSettings instance."""
    return MCPSettings()
