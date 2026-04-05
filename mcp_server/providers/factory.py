"""Provider factory for creating ticket provider instances."""

from mcp_server.config import MCPSettings
from mcp_server.providers.base import TicketProvider
from mcp_server.providers.goodday import GoodDayProvider
from mcp_server.providers.jira import JiraProvider
from mcp_server.providers.linear import LinearProvider


def get_provider(settings: MCPSettings) -> TicketProvider:
    """Create and return the appropriate ticket provider based on settings.

    Switching provider requires only changing TICKET_PROVIDER in .env.
    Zero code changes required.

    Args:
        settings: Application settings containing provider configuration.

    Returns:
        TicketProvider instance for the configured provider.

    Raises:
        ValueError: If the configured provider is not supported.
    """
    providers: dict[str, object] = {
        "goodday": lambda: GoodDayProvider(
            api_key=settings.goodday_api_key,
            project_id=settings.goodday_project_id,
        ),
        "jira": lambda: JiraProvider(
            api_key=settings.jira_api_key,
            base_url=settings.jira_base_url,
            project_key=settings.jira_project_key,
        ),
        "linear": lambda: LinearProvider(
            api_key=settings.linear_api_key,
            team_id=settings.linear_team_id,
        ),
    }
    provider_name = settings.ticket_provider.lower()
    if provider_name not in providers:
        raise ValueError(
            f"Unsupported ticket provider: '{provider_name}'. "
            f"Supported providers: {list(providers.keys())}"
        )
    factory = providers[provider_name]
    assert callable(factory)
    result = factory()
    assert isinstance(result, TicketProvider)
    return result
