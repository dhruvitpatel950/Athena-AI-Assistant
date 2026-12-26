import logging
from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import APIRouter
from fastapi.sse import EventSourceResponse, ServerSentEvent
from pydantic import BaseModel, StringConstraints, model_validator
from sqlalchemy.exc import SQLAlchemyError

from app.adapters.openai_chat import ModelError
from app.api.auth import CurrentUser
from app.orchestrator import chat
from app.services import conversations

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1")

# PostgreSQL cannot store the character \x00.
Question = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, min_length=1, max_length=50_000, pattern=r"^[^\x00]*$"
    ),
]


class ChatRequest(BaseModel):
    conversation_id: int | None = None  # empty: start a new conversation
    content: Question | None = None  # empty: answer the last question again

    @model_validator(mode="after")
    def has_a_question(self):
        if self.conversation_id is None and self.content is None:
            raise ValueError("Send a message, or a conversation to answer again.")
        return self


def _error(code: str, message: str, retryable: bool) -> ServerSentEvent:
    return ServerSentEvent(
        event="error", data={"code": code, "message": message, "retryable": retryable}
    )


@router.post("/chat", response_class=EventSourceResponse)
async def send_message(request: ChatRequest, user: CurrentUser) -> AsyncIterator[ServerSentEvent]:
    try:
        turn = await conversations.start_turn(user.id, request.conversation_id, request.content)
        yield ServerSentEvent(
            event="message_started", data={"conversation_id": turn.conversation_id}
        )
        async for event, data in chat.answer(turn, user):
            yield ServerSentEvent(event=event, data=data)
    except conversations.NotFound:
        yield _error("not_found", "This chat was deleted.", False)
    except ModelError as error:
        yield _error(error.code, error.message, error.retryable)
    except SQLAlchemyError as error:
        logger.error("database not available error=%s", type(error).__name__)
        message = "Athena's database is not available. Check that it is running."
        yield _error("no_database", message, True)
    else:
        yield ServerSentEvent(event="message_completed", data={})
