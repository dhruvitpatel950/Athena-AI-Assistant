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

# The provider rejects these requests before the model runs, so they cost nothing.
NOT_CHARGED = {"no_key", "invalid_key", "no_credit", "rate_limit", "rejected"}

# OpenAI sends these with status 429, the same as a normal rate limit. Waiting does not help.
BILLING_CODES = {
    "insufficient_quota",
    "billing_not_active",
    "credit_balance_exhausted",
    "api_key_spend_limit_exceeded",
    "project_spend_limit_exceeded",
    "organization_spend_limit_exceeded",
    "organization_usage_limit_exceeded",
}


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


def on_together(model: str) -> bool:
    """Together AI names look like "company/model". OpenAI names have no slash."""
    return "/" in model


def _explain(error: openai.APIError, provider: str, key_name: str) -> ModelError:
    if isinstance(error, openai.AuthenticationError):
        return ModelError(
            "invalid_key", f"{provider} rejected the API key. Check {key_name} in .env.", False
        )
    # Together AI uses status 402.
    if error.code in BILLING_CODES or getattr(error, "status_code", None) == 402:
        return ModelError(
            "no_credit",
            f"Your {provider} account has no credit left or reached a limit. Check its billing page.",
            False,
        )
    if isinstance(error, openai.RateLimitError):
        return ModelError("rate_limit", f"{provider} is limiting requests. Wait, then try again.", True)
    if isinstance(error, openai.APIStatusError) and error.status_code < 500:
        return ModelError(
            "rejected", f"{provider} rejected the request. Check CHAT_MODEL in .env.", False
        )
    return ModelError("unavailable", f"{provider} is not available. Try again.", True)


async def stream_reply(
    instructions: str,
    messages: list[dict],
    client: AsyncOpenAI | None = None,
    *,
    tools: list[dict] = [],
    tool_choice: str | dict = "auto",
    deadline: float | None = None,
) -> AsyncIterator[str | TokenUsage | list[dict]]:
    """Yield the answer in small pieces, then its token usage.

    If the model wants to use tools, the last piece is a list. Send it back with the results.
    Raise ModelError if the answer cannot be completed.
    """
    model = settings.chat_model
    if on_together(model):
        provider, key_name = "Together AI", "TOGETHER_API_KEY"
        secret, base_url = settings.together_api_key, settings.together_base_url
    else:
        provider, key_name = "OpenAI", "OPENAI_API_KEY"
        secret, base_url = settings.openai_api_key, None
    api_key = secret.get_secret_value()
    if not client and not api_key:
        raise ModelError("no_key", f"No API key is set. Add {key_name} to .env.", False)

    deadline = deadline or asyncio.get_running_loop().time() + TIME_LIMIT_SECONDS
    items = []
    try:
        async with client or AsyncOpenAI(api_key=api_key, base_url=base_url) as client:
            async with asyncio.timeout_at(deadline):
                stream = await client.responses.create(
                    model=model,
                    instructions=instructions,
                    input=messages,
                    reasoning={"effort": "low"},
                    max_output_tokens=MAX_OUTPUT_TOKENS,
                    # Standard prices. The default, "auto", can use a more expensive tier.
                    service_tier="default",
                    store=False,
                    tools=tools,
                    tool_choice=tool_choice,
                    # The provider saves nothing, so its reasoning must come back with the tool results.
                    include=["reasoning.encrypted_content"],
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
                    elif event.type == "response.output_item.done":
                        items.append(event.item.model_dump(exclude_none=True))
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
                            if any(item["type"] == "function_call" for item in items):
                                yield items
                            return
                        raise ModelError("incomplete", "The answer stopped before the end.", True)
                    elif event.type in ("response.failed", "error"):
                        raise ModelError(
                            "unavailable", f"{provider} could not answer. Try again.", True
                        )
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
        raise _explain(error, provider, key_name) from None
