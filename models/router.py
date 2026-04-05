"""ModelRouter — routes LLM calls to the right backend."""

from typing import Any

from models.openai_client import OpenAIClient
from models.local_client import OllamaClient


class ModelRouter:
    """Routes chat-json calls to the correct LLM backend.

    Chooses provider based on the ``base_url`` configuration:
    - URLs containing "ollama" or "localhost:11434" -> OllamaClient
    - Anything else (default) -> OpenAIClient

    Args:
        api_key: LLM provider API key.
        model_name: Model identifier.
        base_url: Base URL for the LLM endpoint.
    """

    def __init__(
        self,
        api_key: str,
        model_name: str,
        base_url: str = "https://api.openai.com/v1",
    ) -> None:
        self._api_key = api_key
        self._model_name = model_name
        self._base_url = base_url
        self._client = self._create_client()

    def _create_client(self) -> OpenAIClient | OllamaClient:
        """Select client based on configuration."""
        if "ollama" in self._base_url or "localhost:11434" in self._base_url:
            return OllamaClient(
                api_key=self._api_key,
                model_name=self._model_name,
                base_url=self._base_url,
            )
        return OpenAIClient(
            api_key=self._api_key,
            model_name=self._model_name,
        )

    async def chat_json(
        self,
        system_prompt: str,
        user_message: str,
        temperature: float = 0.2,
    ) -> dict[str, Any]:
        """Route chat-json call to the appropriate backend.

        Args:
            system_prompt: System prompt for the assistant.
            user_message: User message content.
            temperature: Sampling temperature.

        Returns:
            Parsed JSON response.
        """
        return await self._client.chat_json(
            system_prompt, user_message, temperature,
        )

    async def close(self) -> None:
        """Release resources for clients that need it."""
        if isinstance(self._client, OllamaClient):
            await self._client.close()
