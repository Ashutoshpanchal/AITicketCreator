"""LLM helper — routes chat-JSON calls through the configured model router."""

import logging
import time
import uuid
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


def _get_langfuse() -> Any | None:
    """Return a Langfuse client if credentials are configured, else None."""
    from api.config import get_settings
    settings = get_settings()
    if not settings.langfuse_public_key or not settings.langfuse_secret_key:
        return None
    try:
        from langfuse import Langfuse  # type: ignore[import]
        return Langfuse(
            public_key=settings.langfuse_public_key,
            secret_key=settings.langfuse_secret_key,
            host=settings.langfuse_host,
        )
    except Exception:
        logger.debug("Langfuse not available — tracing disabled.")
        return None


async def call_llm(
    system_prompt: str,
    user_message: str,
    temperature: float = 0.2,
    trace_id: str | None = None,
    name: str = "llm-call",
) -> dict[str, Any]:
    """Call the configured LLM with a system prompt and user message.

    Traces the call to Langfuse when credentials are configured.

    Args:
        system_prompt: System prompt for the assistant.
        user_message: User message content.
        temperature: Sampling temperature (lower = more deterministic).
        trace_id: Optional Langfuse trace ID to attach this generation to.
        name: Label for this generation in Langfuse.

    Returns:
        Parsed JSON response as dictionary.

    Raises:
        ValueError: If the response cannot be parsed as JSON.
    """
    from api.config import get_settings
    settings = get_settings()

    router = get_model_router()
    lf = _get_langfuse()
    generation = None

    if lf is not None:
        try:
            trace = lf.trace(id=trace_id or str(uuid.uuid4()))
            generation = trace.generation(
                name=name,
                model=settings.llm_model_name,
                input=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_message},
                ],
                metadata={"temperature": temperature},
            )
        except Exception:
            logger.debug("Langfuse generation start failed — continuing without tracing.")
            generation = None

    start = time.monotonic()
    result = await router.chat_json(system_prompt, user_message, temperature)
    elapsed_ms = int((time.monotonic() - start) * 1000)

    if generation is not None:
        try:
            generation.end(output=result, metadata={"latency_ms": elapsed_ms})
            lf.flush()
        except Exception:
            logger.debug("Langfuse generation end failed.")

    return result
