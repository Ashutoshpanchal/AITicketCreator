"""Ollama (local LLM) wrapper — calls self-hosted Ollama and returns parsed JSON."""

import json
from typing import Any

import httpx


class OllamaClient:
    """Wraps Ollama's OpenAI-compatible API with JSON parsing.

    By default calls http://localhost:11434/v1 so no API key is required.

    Args:
        api_key: Ignored (Ollama does not require auth).
        model_name: Ollama model tag (e.g. "llama3.1:8b-instruct").
        base_url: Ollama host URL.
    """

    def __init__(
        self,
        api_key: str = "",
        model_name: str = "llama3.1:8b-instruct",
        base_url: str = "http://localhost:11434/v1",
    ) -> None:
        self.model_name = model_name
        self.base_url = base_url.rstrip("/")
        self._client = httpx.AsyncClient(
            base_url=self.base_url,
            headers={"Authorization": f"Bearer {api_key}"},
        )

    async def chat_json(
        self,
        system_prompt: str,
        user_message: str,
        temperature: float = 0.2,
    ) -> dict[str, Any]:
        """Send a message to Ollama and return parsed JSON.

        Args:
            system_prompt: System prompt for the assistant.
            user_message: User message content.
            temperature: Sampling temperature.

        Returns:
            Parsed JSON response.

        Raises:
            ValueError: If response is not valid JSON.
            httpx.HTTPError: If the HTTP call fails.
        """
        response = await self._client.post(
            "/chat/completions",
            json={
                "model": self.model_name,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_message},
                ],
                "temperature": temperature,
            },
        )
        response.raise_for_status()
        data = response.json()
        content = data.get("choices", [{}])[0].get("message", {}).get("content", "{}")
        try:
            return json.loads(content)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Ollama returned invalid JSON: {content[:200]}") from exc

    async def close(self) -> None:
        """Close the underlying HTTP client."""
        await self._client.aclose()
