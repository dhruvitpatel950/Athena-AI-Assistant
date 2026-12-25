import asyncio
import logging
from collections.abc import AsyncIterator
from dataclasses import dataclass

import openai
from openai import AsyncOpenAI

from app.core.config import settings

logger = logging.getLogger(__name__)

TIME_LIMIT_SECONDS = 120
# Reasoning tokens count too, so this is larger than the longest visible answer.
MAX_OUTPUT_TOKENS = 8000

# OpenAI rejects these requests before the model runs, so they cost nothing.
NOT_CHARGED = {"no_key", "invalid_key", "no_credit", "rate_limit", "rejected"}


@dataclass
class TokenUsage:
    input_tokens: int  # includes the cached and cache-write tokens
    cached_tokens: int
    cache_write_tokens: int
    output_tokens: int


class ModelError(Exception):
    def __init__(self, code: str, message: str, retryable: bool) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.retryable = retryable


def _explain(error: openai.APIError) -> ModelError:
    if isinstance(error, openai.AuthenticationError):
        return ModelError(
            "invalid_key", "OpenAI rejected the API key. Check OPENAI_API_KEY in .env.", False
        )
    if error.code == "insufficient_quota":
        return ModelError("no_credit", "Your OpenAI account has no credit left.", False)
    if isinstance(error, openai.RateLimitError):
        return ModelError("rate_limit", "OpenAI is limiting requests. Wait, then try again.", True)
    if isinstance(error, openai.APIStatusError) and error.status_code < 500:
        return ModelError(
            "rejected", "OpenAI rejected the request. Check OPENAI_MODEL in .env.", False
        )
    return ModelError("unavailable", "OpenAI is not available. Try again.", True)


async def stream_reply(
    instructions: str, messages: list[dict[str, str]], client: AsyncOpenAI | None = None
) -> AsyncIterator[str | TokenUsage]:
    """Yield the answer in small pieces, then its token usage.

    Raise ModelError if the answer cannot be completed.
    """
    api_key = settings.openai_api_key.get_secret_value()
    if not client and not api_key:
        raise ModelError("no_key", "No API key is set. Add OPENAI_API_KEY to .env.", False)

    deadline = asyncio.get_running_loop().time() + TIME_LIMIT_SECONDS
    try:
        async with client or AsyncOpenAI(api_key=api_key) as client:
            async with asyncio.timeout_at(deadline):
                stream = await client.responses.create(
                    model=settings.openai_model,
                    instructions=instructions,
                    input=messages,
                    reasoning={"effort": "low"},
                    max_output_tokens=MAX_OUTPUT_TOKENS,
                    # Standard prices. The default, "auto", can use a more expensive tier.
                    service_tier="default",
                    store=False,
                    stream=True,
                )
            async with stream:
                while True:
                    async with asyncio.timeout_at(deadline):
                        event = await anext(stream, None)
                    if event is None:
                        raise ModelError("interrupted", "The answer was interrupted.", True)
                    if event.type in ("response.output_text.delta", "response.refusal.delta"):
                        yield event.delta
                    elif event.type in ("response.completed", "response.incomplete"):
                        if usage := event.response.usage:
                            logger.info(
                                "chat model=%s input_tokens=%d output_tokens=%d",
                                event.response.model,
                                usage.input_tokens,
                                usage.output_tokens,
                            )
                            details = usage.input_tokens_details
                            yield TokenUsage(
                                input_tokens=usage.input_tokens,
                                cached_tokens=details.cached_tokens,
                                cache_write_tokens=details.cache_write_tokens,
                                output_tokens=usage.output_tokens,
                            )
                        if event.type == "response.completed":
                            return
                        raise ModelError("incomplete", "The answer stopped before the end.", True)
                    elif event.type in ("response.failed", "error"):
                        raise ModelError("unavailable", "OpenAI could not answer. Try again.", True)
    except TimeoutError:
        raise ModelError("timeout", "The answer took too long. Try again.", True) from None
    except openai.APIError as error:
        # Do not log the error text, because it can contain the message or part of the key.
        logger.warning(
            "chat failed error=%s code=%s request_id=%s",
            type(error).__name__,
            error.code,
            getattr(error, "request_id", None),
        )
        raise _explain(error) from None
