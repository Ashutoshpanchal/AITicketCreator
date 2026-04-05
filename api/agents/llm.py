"""LLM helper — routes chat-JSON calls through the configured model router."""

import logging
from typing import Any

from models.router import ModelRouter

logger = logging.getLogger(__name__)


def get_model_router() -> ModelRouter:
    """Build a ModelRouter from current application settings.

    Returns:
        Configured ModelRouter instance.
    """
    from api.config import get_settings
    settings = get_settings()
    return ModelRouter(
        api_key=settings.llm_api_key,
        model_name=settings.llm_model_name,
        base_url=settings.llm_base_url,
    )


async def call_llm(
    system_prompt: str,
    user_message: str,
    temperature: float = 0.2,
) -> dict[str, Any]:
    """Call the configured LLM with a system prompt and user message.

    Args:
        system_prompt: System prompt for the assistant.
        user_message: User message content.
        temperature: Sampling temperature (lower = more deterministic).

    Returns:
        Parsed JSON response as dictionary.

    Raises:
        ValueError: If the response cannot be parsed as JSON.
    """
    router = get_model_router()
    return await router.chat_json(system_prompt, user_message, temperature)
