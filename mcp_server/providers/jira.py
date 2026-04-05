"""Jira ticket provider implementation."""

import logging
from typing import Any

import httpx

from mcp_server.providers.base import TicketProvider

logger = logging.getLogger(__name__)

JIRA_ISSUE_TYPE_MAP = {
    "Epic": "Epic",
    "Story": "Story",
    "Task": "Task",
}


class JiraProvider(TicketProvider):
    """Atlassian Jira ticket provider."""

    def __init__(self, api_key: str, base_url: str, project_key: str) -> None:
        """Initialize JiraProvider with API credentials.

        Args:
            api_key: Jira API token for authentication (Base64 encoded user:token).
            base_url: Jira instance base URL (e.g., https://company.atlassian.net).
            project_key: Jira project key (e.g., PROJ).
        """
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")
        self._project_key = project_key
        self._headers = {
            "Authorization": f"Basic {api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

    async def create_ticket(self, ticket: dict[str, Any]) -> dict[str, Any]:
        """Create a new issue in Jira.

        Args:
            ticket: Dictionary with issue fields (summary, description, type, etc.).

        Returns:
            Dictionary with created issue data including Jira issue key.
        """
        issue_type = JIRA_ISSUE_TYPE_MAP.get(str(ticket.get("type", "Task")), "Task")
        payload: dict[str, Any] = {
            "fields": {
                "project": {"key": self._project_key},
                "summary": ticket.get("summary", ""),
                "issuetype": {"name": issue_type},
            }
        }
        if ticket.get("description"):
            payload["fields"]["description"] = {
                "type": "doc",
                "version": 1,
                "content": [
                    {
                        "type": "paragraph",
                        "content": [{"type": "text", "text": ticket["description"]}],
                    }
                ],
            }
        if ticket.get("priority"):
            payload["fields"]["priority"] = {"name": str(ticket["priority"])}
        if ticket.get("story_points"):
            payload["fields"]["story_points"] = ticket["story_points"]

        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                f"{self._base_url}/rest/api/3/issue",
                json=payload,
                headers=self._headers,
            )
            response.raise_for_status()
            data: dict[str, Any] = response.json()
            return {"provider_id": data.get("key", ""), "raw": data}

    async def get_ticket(self, ticket_id: str) -> dict[str, Any]:
        """Retrieve a Jira issue by key.

        Args:
            ticket_id: Jira issue key (e.g., PROJ-123).

        Returns:
            Dictionary with issue data.
        """
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(
                f"{self._base_url}/rest/api/3/issue/{ticket_id}",
                headers=self._headers,
            )
            response.raise_for_status()
            data: dict[str, Any] = response.json()
            return data

    async def update_ticket(
        self, ticket_id: str, data: dict[str, Any]
    ) -> dict[str, Any]:
        """Update an existing Jira issue.

        Args:
            ticket_id: Jira issue key.
            data: Fields to update.

        Returns:
            Dictionary with updated issue data.
        """
        fields: dict[str, Any] = {}
        if "summary" in data:
            fields["summary"] = data["summary"]
        if "description" in data:
            fields["description"] = {
                "type": "doc",
                "version": 1,
                "content": [
                    {
                        "type": "paragraph",
                        "content": [{"type": "text", "text": data["description"]}],
                    }
                ],
            }
        if "priority" in data:
            fields["priority"] = {"name": data["priority"]}

        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.put(
                f"{self._base_url}/rest/api/3/issue/{ticket_id}",
                json={"fields": fields},
                headers=self._headers,
            )
            response.raise_for_status()
            return {"ticket_id": ticket_id, "updated_fields": fields}
