"""Abstract base class for ticket provider implementations."""

from abc import ABC, abstractmethod
from typing import Any


class TicketProvider(ABC):
    """Abstract base for ticket management providers (GoodDay, Jira, Linear)."""

    @abstractmethod
    async def create_ticket(self, ticket: dict[str, Any]) -> dict[str, Any]:
        """Create a new ticket in the provider system.

        Args:
            ticket: Dictionary containing ticket fields.

        Returns:
            Dictionary with created ticket data including provider-assigned ID.
        """

    @abstractmethod
    async def get_ticket(self, ticket_id: str) -> dict[str, Any]:
        """Retrieve a ticket by its provider ID.

        Args:
            ticket_id: Provider-specific ticket identifier.

        Returns:
            Dictionary with ticket data.
        """

    @abstractmethod
    async def update_ticket(
        self, ticket_id: str, data: dict[str, Any]
    ) -> dict[str, Any]:
        """Update an existing ticket in the provider system.

        Args:
            ticket_id: Provider-specific ticket identifier.
            data: Dictionary with fields to update.

        Returns:
            Dictionary with updated ticket data.
        """
