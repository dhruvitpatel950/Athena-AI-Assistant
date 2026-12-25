from collections.abc import AsyncIterator

import anyio

from app.adapters import openai_chat
from app.core.config import settings
from app.services import conversations, costs

INSTRUCTIONS = """You are Athena, a personal AI assistant. Be calm, precise, and clear.
Say when you are not sure. You cannot read the user's documents, search the web, \
or take actions yet. Say so if the user asks for that."""


async def answer(turn: conversations.Turn) -> AsyncIterator[str]:
    """Yield the answer in small pieces, and save it with its cost.

    Raise ModelError if the answer cannot be completed.
    """
    model = settings.openai_model
    # Save the call first, so no answer can cost money without a record.
    call_id = await costs.start(model)
    text = ""
    complete = False
    try:
        async for part in openai_chat.stream_reply(INSTRUCTIONS, turn.history):
            if isinstance(part, openai_chat.TokenUsage):
                await costs.finish(call_id, model, part)
            else:
                text += part
                yield part
        complete = True
    except openai_chat.ModelError as error:
        if error.code in openai_chat.NOT_CHARGED:
            await costs.discard(call_id)
        raise
    finally:
        # Stop cancels this function. The shield lets it save the part that the user already saw.
        with anyio.CancelScope(shield=True):
            await conversations.save_answer(turn.answer_id, text, complete)
