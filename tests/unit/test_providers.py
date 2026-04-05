"""Unit tests for ticket provider implementations."""

import json
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from mcp_server.providers.base import TicketProvider
from mcp_server.providers.factory import get_provider
from mcp_server.providers.goodday import GoodDayProvider
from mcp_server.providers.jira import JiraProvider
from mcp_server.providers.linear import LinearProvider


class TestTicketProviderABC:
    """Tests for the abstract TicketProvider base class."""

    def test_cannot_instantiate_abstract(self) -> None:
        """Test that TicketProvider cannot be instantiated directly."""
        with pytest.raises(TypeError):
            TicketProvider()  # type: ignore[abstract]


class TestGoodDayProvider:
    """Tests for the GoodDay ticket provider."""

    def test_init(self) -> None:
        """Test provider initialization."""
        provider = GoodDayProvider(api_key="test_key", project_id="proj_123")
        assert provider._api_key == "test_key"
        assert provider._project_id == "proj_123"

    def test_map_priority_low(self) -> None:
        """Test priority mapping for Low."""
        assert GoodDayProvider._map_priority("Low") == 1

    def test_map_priority_medium(self) -> None:
        """Test priority mapping for Medium."""
        assert GoodDayProvider._map_priority("Medium") == 2

    def test_map_priority_high(self) -> None:
        """Test priority mapping for High."""
        assert GoodDayProvider._map_priority("High") == 3

    def test_map_priority_critical(self) -> None:
        """Test priority mapping for Critical."""
        assert GoodDayProvider._map_priority("Critical") == 4

    def test_map_priority_unknown(self) -> None:
        """Test priority mapping defaults to 2 for unknown."""
        assert GoodDayProvider._map_priority("Unknown") == 2

    @pytest.mark.asyncio
    async def test_create_ticket(self) -> None:
        """Test creating a GoodDay task."""
        provider = GoodDayProvider(api_key="key", project_id="proj")
        mock_response = MagicMock()
        mock_response.json.return_value = {"id": "gd-123", "name": "Test task"}
        mock_response.raise_for_status = MagicMock()

        with patch("httpx.AsyncClient") as mock_client_cls:
            mock_client = AsyncMock()
            mock_client.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client.__aexit__ = AsyncMock(return_value=False)
            mock_client.post = AsyncMock(return_value=mock_response)
            mock_client_cls.return_value = mock_client

            result = await provider.create_ticket(
                {"summary": "Test task", "description": "Description", "priority": "High"}
            )
            assert result["provider_id"] == "gd-123"

    @pytest.mark.asyncio
    async def test_get_ticket(self) -> None:
        """Test getting a GoodDay task."""
        provider = GoodDayProvider(api_key="key", project_id="proj")
        mock_response = MagicMock()
        mock_response.json.return_value = {"id": "gd-123"}
        mock_response.raise_for_status = MagicMock()

        with patch("httpx.AsyncClient") as mock_client_cls:
            mock_client = AsyncMock()
            mock_client.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client.__aexit__ = AsyncMock(return_value=False)
            mock_client.get = AsyncMock(return_value=mock_response)
            mock_client_cls.return_value = mock_client

            result = await provider.get_ticket("gd-123")
            assert result["id"] == "gd-123"

    @pytest.mark.asyncio
    async def test_update_ticket(self) -> None:
        """Test updating a GoodDay task."""
        provider = GoodDayProvider(api_key="key", project_id="proj")
        mock_response = MagicMock()
        mock_response.json.return_value = {"id": "gd-123", "name": "Updated"}
        mock_response.raise_for_status = MagicMock()

        with patch("httpx.AsyncClient") as mock_client_cls:
            mock_client = AsyncMock()
            mock_client.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client.__aexit__ = AsyncMock(return_value=False)
            mock_client.post = AsyncMock(return_value=mock_response)
            mock_client_cls.return_value = mock_client

            result = await provider.update_ticket("gd-123", {"summary": "Updated"})
            assert result["id"] == "gd-123"


class TestJiraProvider:
    """Tests for the Jira ticket provider."""

    def test_init(self) -> None:
        """Test provider initialization."""
        provider = JiraProvider(
            api_key="b64_key",
            base_url="https://company.atlassian.net",
            project_key="PROJ",
        )
        assert provider._project_key == "PROJ"
        assert provider._base_url == "https://company.atlassian.net"

    def test_base_url_strips_trailing_slash(self) -> None:
        """Test that trailing slash is stripped from base_url."""
        provider = JiraProvider(
            api_key="key", base_url="https://company.atlassian.net/", project_key="P"
        )
        assert not provider._base_url.endswith("/")

    @pytest.mark.asyncio
    async def test_create_ticket(self) -> None:
        """Test creating a Jira issue."""
        provider = JiraProvider(api_key="key", base_url="https://jira.example.com", project_key="P")
        mock_response = MagicMock()
        mock_response.json.return_value = {"key": "P-123", "id": "10001"}
        mock_response.raise_for_status = MagicMock()

        with patch("httpx.AsyncClient") as mock_client_cls:
            mock_client = AsyncMock()
            mock_client.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client.__aexit__ = AsyncMock(return_value=False)
            mock_client.post = AsyncMock(return_value=mock_response)
            mock_client_cls.return_value = mock_client

            result = await provider.create_ticket(
                {"summary": "Test", "type": "Story", "description": "Desc"}
            )
            assert result["provider_id"] == "P-123"


class TestLinearProvider:
    """Tests for the Linear ticket provider."""

    def test_init(self) -> None:
        """Test provider initialization."""
        provider = LinearProvider(api_key="lin_key", team_id="team_123")
        assert provider._api_key == "lin_key"
        assert provider._team_id == "team_123"

    @pytest.mark.asyncio
    async def test_create_ticket(self) -> None:
        """Test creating a Linear issue."""
        provider = LinearProvider(api_key="key", team_id="team1")
        mock_response = MagicMock()
        mock_response.json.return_value = {
            "data": {
                "issueCreate": {
                    "success": True,
                    "issue": {"id": "lin-123", "identifier": "ENG-1", "title": "Test"},
                }
            }
        }
        mock_response.raise_for_status = MagicMock()

        with patch("httpx.AsyncClient") as mock_client_cls:
            mock_client = AsyncMock()
            mock_client.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client.__aexit__ = AsyncMock(return_value=False)
            mock_client.post = AsyncMock(return_value=mock_response)
            mock_client_cls.return_value = mock_client

            result = await provider.create_ticket({"summary": "Test", "priority": "High"})
            assert result["provider_id"] == "lin-123"


class TestProviderFactory:
    """Tests for the provider factory function."""

    def test_get_goodday_provider(self) -> None:
        """Test factory returns GoodDayProvider for goodday config."""
        from mcp_server.config import MCPSettings

        settings = MCPSettings(
            ticket_provider="goodday", goodday_api_key="key", goodday_project_id="proj"
        )
        provider = get_provider(settings)
        assert isinstance(provider, GoodDayProvider)

    def test_get_jira_provider(self) -> None:
        """Test factory returns JiraProvider for jira config."""
        from mcp_server.config import MCPSettings

        settings = MCPSettings(
            ticket_provider="jira",
            jira_api_key="key",
            jira_base_url="https://jira.example.com",
            jira_project_key="PROJ",
        )
        provider = get_provider(settings)
        assert isinstance(provider, JiraProvider)

    def test_get_linear_provider(self) -> None:
        """Test factory returns LinearProvider for linear config."""
        from mcp_server.config import MCPSettings

        settings = MCPSettings(
            ticket_provider="linear", linear_api_key="key", linear_team_id="team"
        )
        provider = get_provider(settings)
        assert isinstance(provider, LinearProvider)

    def test_invalid_provider_raises(self) -> None:
        """Test factory raises ValueError for unknown provider."""
        from mcp_server.config import MCPSettings

        settings = MCPSettings(ticket_provider="unknown_provider")
        with pytest.raises(ValueError, match="Unsupported ticket provider"):
            get_provider(settings)

    def test_switch_provider_no_code_changes(self) -> None:
        """Test that switching provider only requires env change."""
        from mcp_server.config import MCPSettings

        for provider_name, provider_class in [
            ("goodday", GoodDayProvider),
            ("jira", JiraProvider),
            ("linear", LinearProvider),
        ]:
            settings = MCPSettings(ticket_provider=provider_name)
            provider = get_provider(settings)
            assert isinstance(provider, provider_class)
