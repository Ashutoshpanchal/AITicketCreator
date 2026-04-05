"""GoodDay ticket provider implementation."""

import logging
from typing import Any

import httpx

from mcp_server.providers.base import TicketProvider

logger = logging.getLogger(__name__)

GOODDAY_API_BASE = "https://api.goodday.work/2.0"


class GoodDayProvider(TicketProvider):
    """GoodDay project management ticket provider."""

    def __init__(self, api_key: str, project_id: str) -> None:
        """Initialize GoodDayProvider with API credentials.

        Args:
            api_key: GoodDay API key for authentication.
            project_id: GoodDay project ID to create tasks in.
        """
        self._api_key = api_key
        self._project_id = project_id
        self._headers = {
            "gd-api-token": api_key,
            "Content-Type": "application/json",
        }

    async def create_ticket(self, ticket: dict[str, Any]) -> dict[str, Any]:
        """Create a new task in GoodDay.

        Args:
            ticket: Dictionary with task fields (summary, description, etc.).

        Returns:
            Dictionary with created task data including GoodDay task ID.
        """
        payload: dict[str, Any] = {
            "name": ticket.get("summary", ""),
            "message": ticket.get("description", ""),
            "projectId": self._project_id,
        }
        if ticket.get("priority"):
            payload["priority"] = self._map_priority(str(ticket["priority"]))
        if ticket.get("assigned_to"):
            payload["assignedUserId"] = ticket["assigned_to"]

        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                f"{GOODDAY_API_BASE}/project/{self._project_id}/task",
                json=payload,
                headers=self._headers,
            )
            response.raise_for_status()
            data: dict[str, Any] = response.json()
            return {"provider_id": data.get("id", ""), "raw": data}

    async def get_ticket(self, ticket_id: str) -> dict[str, Any]:
        """Retrieve a GoodDay task by ID.

        Args:
            ticket_id: GoodDay task identifier.

        Returns:
            Dictionary with task data.
        """
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(
                f"{GOODDAY_API_BASE}/task/{ticket_id}",
                headers=self._headers,
            )
            response.raise_for_status()
            data: dict[str, Any] = response.json()
            return data

    async def update_ticket(
        self, ticket_id: str, data: dict[str, Any]
    ) -> dict[str, Any]:
        """Update an existing GoodDay task.

        Args:
            ticket_id: GoodDay task identifier.
            data: Fields to update.

        Returns:
            Dictionary with updated task data.
        """
        payload: dict[str, Any] = {}
        if "summary" in data:
            payload["name"] = data["summary"]
        if "description" in data:
            payload["message"] = data["description"]
        if "priority" in data:
            payload["priority"] = self._map_priority(str(data["priority"]))

        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                f"{GOODDAY_API_BASE}/task/{ticket_id}",
                json=payload,
                headers=self._headers,
            )
            response.raise_for_status()
            result: dict[str, Any] = response.json()
            return result

    @staticmethod
    def _map_priority(priority: str) -> int:
        """Map string priority to GoodDay numeric priority.

        Args:
            priority: Priority string (Low|Medium|High|Critical).

        Returns:
            GoodDay numeric priority value.
        """
        mapping = {"Low": 1, "Medium": 2, "High": 3, "Critical": 4}
        return mapping.get(priority, 2)
