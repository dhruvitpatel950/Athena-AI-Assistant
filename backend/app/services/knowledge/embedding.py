from app.adapters import openai_embeddings
from app.adapters.openai_chat import NOT_CHARGED, ModelError
from app.services import costs


async def embed(user_id: int, texts: list[str]) -> list[list[float]]:
    """Return one vector for each text, and save the cost."""
    # Save the call first, so no request can cost money without a record.
    call_id = await costs.start(user_id, openai_embeddings.MODEL)
    try:
        vectors, usage = await openai_embeddings.embed(texts)
    except ModelError as error:
        if error.code in NOT_CHARGED:
            await costs.discard(call_id)
        raise
    await costs.finish(call_id, openai_embeddings.MODEL, usage)
    return vectors
