"""OpenAI LLM wrapper — calls OpenAI chat completion and returns parsed JSON."""

import json
from typing import Any

import openai


class OpenAIClient:
    """Wraps OpenAI async chat completion with JSON parsing.

    Args:
        api_key: OpenAI API key.
        model_name: Model identifier (e.g. "gpt-4o-mini").
    """

    def __init__(self, api_key: str, model_name: str) -> None:
        self.api_key = api_key
        self.model_name = model_name
        self._client = openai.AsyncOpenAI(api_key=api_key)

    async def chat_json(
        self,
        system_prompt: str,
        user_message: str,
        temperature: float = 0.2,
    ) -> dict[str, Any]:
        """Send a message and return parsed JSON.

        Args:
            system_prompt: System prompt for the assistant.
            user_message: User message content.
            temperature: Sampling temperature.

        Returns:
            Parsed JSON response.

        Raises:
            ValueError: If response is not valid JSON.
        """
        response = await self._client.chat.completions.create(
            model=self.model_name,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_message},
            ],
            temperature=temperature,
            response_format={"type": "json_object"},
        )
        content = response.choices[0].message.content or "{}"
        try:
            return json.loads(content)
        except json.JSONDecodeError as exc:
            raise ValueError(f"OpenAI returned invalid JSON: {content[:200]}") from exc
