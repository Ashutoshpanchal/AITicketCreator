"""Linear ticket provider implementation."""

import logging
from typing import Any

import httpx

from mcp_server.providers.base import TicketProvider

logger = logging.getLogger(__name__)

LINEAR_API_URL = "https://api.linear.app/graphql"

LINEAR_PRIORITY_MAP = {
    "Critical": 1,
    "High": 2,
    "Medium": 3,
    "Low": 4,
}


class LinearProvider(TicketProvider):
    """Linear issue tracker ticket provider."""

    def __init__(self, api_key: str, team_id: str) -> None:
        """Initialize LinearProvider with API credentials.

        Args:
            api_key: Linear API key for authentication.
            team_id: Linear team ID to create issues in.
        """
        self._api_key = api_key
        self._team_id = team_id
        self._headers = {
            "Authorization": api_key,
            "Content-Type": "application/json",
        }

    async def create_ticket(self, ticket: dict[str, Any]) -> dict[str, Any]:
        """Create a new issue in Linear.

        Args:
            ticket: Dictionary with issue fields.

        Returns:
            Dictionary with created issue data including Linear issue ID.
        """
        priority = LINEAR_PRIORITY_MAP.get(str(ticket.get("priority", "Medium")), 3)
        variables: dict[str, Any] = {
            "input": {
                "teamId": self._team_id,
                "title": ticket.get("summary", ""),
                "description": ticket.get("description", ""),
                "priority": priority,
            }
        }
        mutation = """
        mutation CreateIssue($input: IssueCreateInput!) {
            issueCreate(input: $input) {
                success
                issue {
                    id
                    identifier
                    title
                    url
                }
            }
        }
        """
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                LINEAR_API_URL,
                json={"query": mutation, "variables": variables},
                headers=self._headers,
            )
            response.raise_for_status()
            data: dict[str, Any] = response.json()
            issue = data.get("data", {}).get("issueCreate", {}).get("issue", {})
            return {"provider_id": issue.get("id", ""), "raw": data}

    async def get_ticket(self, ticket_id: str) -> dict[str, Any]:
        """Retrieve a Linear issue by ID.

        Args:
            ticket_id: Linear issue identifier.

        Returns:
            Dictionary with issue data.
        """
        query = """
        query GetIssue($id: String!) {
            issue(id: $id) {
                id
                identifier
                title
                description
                priority
                state { name }
            }
        }
        """
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                LINEAR_API_URL,
                json={"query": query, "variables": {"id": ticket_id}},
                headers=self._headers,
            )
            response.raise_for_status()
            data: dict[str, Any] = response.json()
            result: dict[str, Any] = data.get("data", {}).get("issue", {})
            return result

    async def update_ticket(
        self, ticket_id: str, data: dict[str, Any]
    ) -> dict[str, Any]:
        """Update an existing Linear issue.

        Args:
            ticket_id: Linear issue identifier.
            data: Fields to update.

        Returns:
            Dictionary with updated issue data.
        """
        input_data: dict[str, Any] = {}
        if "summary" in data:
            input_data["title"] = data["summary"]
        if "description" in data:
            input_data["description"] = data["description"]
        if "priority" in data:
            input_data["priority"] = LINEAR_PRIORITY_MAP.get(str(data["priority"]), 3)

        mutation = """
        mutation UpdateIssue($id: String!, $input: IssueUpdateInput!) {
            issueUpdate(id: $id, input: $input) {
                success
                issue { id identifier title }
            }
        }
        """
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                LINEAR_API_URL,
                json={
                    "query": mutation,
                    "variables": {"id": ticket_id, "input": input_data},
                },
                headers=self._headers,
            )
            response.raise_for_status()
            result: dict[str, Any] = response.json()
            return result
