"""Pydantic Settings configuration for the FastAPI application."""

from functools import lru_cache

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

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

    # Claude (Anthropic) API key for code writer/reviewer/tester agents
    anthropic_api_key: str = ""

    # LLM (any OpenAI-compatible endpoint — OpenAI, NVIDIA, etc.)
    llm_api_key: str = ""
    llm_base_url: str = "https://api.openai.com/v1"
    llm_model_name: str = "gpt-4o-mini"

    # Langfuse observability
    langfuse_public_key: str = ""
    langfuse_secret_key: str = ""
    langfuse_host: str = "https://cloud.langfuse.com"

    # App settings
    app_name: str = "AITicketCreator"
    app_version: str = "1.0.0"
    debug: bool = False
    projects_dir: str = "/app/projects"

    model_config = {"env_file": ".env", "case_sensitive": False, "extra": "ignore"}


@lru_cache
def get_settings() -> Settings:
    """Return cached Settings instance."""
    return Settings()
