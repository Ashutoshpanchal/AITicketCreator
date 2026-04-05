"""MCP Client for FastAPI to communicate with MCP Server."""

import logging
from typing import Any

import httpx

logger = logging.getLogger(__name__)


class MCPClient:
    """HTTP client for calling MCP Server tools via HTTP POST."""

    def __init__(self, base_url: str) -> None:
        """Initialise the MCP client.

        Args:
            base_url: Base URL of the MCP server (e.g. http://mcp_server:8001).
        """
        self.base_url = base_url.rstrip("/")

    async def call_tool(self, tool_name: str, arguments: dict[str, Any]) -> Any:
        """Call an MCP tool via HTTP POST to /tools/{tool_name}.

        Args:
            tool_name: Name of the MCP tool to invoke.
            arguments: Dictionary of arguments to pass to the tool.

        Returns:
            Parsed JSON response from the tool.

        Raises:
            httpx.HTTPStatusError: If the server returns a non-2xx response.
            httpx.RequestError: If the request cannot be sent.
        """
        url = f"{self.base_url}/tools/{tool_name}"
        logger.debug("Calling MCP tool %s at %s", tool_name, url)
        async with httpx.AsyncClient(timeout=120.0) as client:
            response = await client.post(url, json=arguments)
            response.raise_for_status()
            data = response.json()
            logger.debug("MCP tool %s returned: %s", tool_name, str(data)[:200])
            return data

    async def health_check(self) -> bool:
        """Check if the MCP server is reachable and healthy.

        Returns:
            True if the server responds with a healthy status, False otherwise.
        """
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                response = await client.get(f"{self.base_url}/health")
                return response.status_code == 200
        except httpx.RequestError as exc:
            logger.warning("MCP server health check failed: %s", exc)
            return False
