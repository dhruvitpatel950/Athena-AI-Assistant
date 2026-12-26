import logging

import openai
from openai import AsyncOpenAI

from app.adapters.openai_chat import ModelError, TokenUsage, _explain
from app.core.config import settings

logger = logging.getLogger(__name__)

MODEL = "text-embedding-3-small"
DIMENSIONS = 1536
MAX_TEXTS = 64  # one request can have 300,000 tokens, and a chunk stays far below 4,000
TIME_LIMIT_SECONDS = 60


async def embed(
    texts: list[str], client: AsyncOpenAI | None = None
) -> tuple[list[list[float]], TokenUsage]:
    """Return one vector for each text, up to MAX_TEXTS. Raise ModelError if this fails."""
    api_key = settings.openai_api_key.get_secret_value()
    if not client and not api_key:
        raise ModelError("no_key", "No API key is set. Add OPENAI_API_KEY to .env.", False)
    try:
        async with client or AsyncOpenAI(api_key=api_key, timeout=TIME_LIMIT_SECONDS) as client:
            answer = await client.embeddings.create(model=MODEL, input=texts)
    except openai.APIError as error:
        # Do not log the error text, because it can contain a part of the document or the key.
        logger.warning("embedding failed error=%s code=%s", type(error).__name__, error.code)
        failure = _explain(error, "OpenAI", "OPENAI_API_KEY")
        if failure.code == "rejected":
            failure = ModelError("rejected", "OpenAI could not process this text.", False)
        raise failure from None
    return [item.embedding for item in answer.data], TokenUsage(answer.usage.prompt_tokens, 0, 0, 0)
