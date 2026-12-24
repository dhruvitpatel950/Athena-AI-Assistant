from collections.abc import AsyncIterator
from typing import Annotated, Literal

from fastapi import APIRouter
from fastapi.sse import EventSourceResponse, ServerSentEvent
from pydantic import BaseModel, Field, field_validator

from app.adapters import openai_chat

INSTRUCTIONS = """You are Athena, a personal AI assistant. Be calm, precise, and clear.
Say when you are not sure. You cannot read the user's documents, search the web, \
or take actions yet. Say so if the user asks for that."""

# shortcut: older messages are forgotten, replace with a token limit when long chats need it
HISTORY_LIMIT = 20

router = APIRouter(prefix="/api/v1")


class Message(BaseModel):
    role: Literal["user", "assistant"]
    content: Annotated[str, Field(min_length=1, max_length=50_000)]


class ChatRequest(BaseModel):
    # shortcut: the browser sends the history, until PostgreSQL saves it in Phase 2
    messages: Annotated[list[Message], Field(min_length=1)]

    @field_validator("messages")
    @classmethod
    def last_message_is_from_user(cls, messages: list[Message]) -> list[Message]:
        if messages[-1].role != "user":
            raise ValueError("The last message must be from the user.")
        return messages


@router.post("/chat", response_class=EventSourceResponse)
async def chat(request: ChatRequest) -> AsyncIterator[ServerSentEvent]:
    history = [message.model_dump() for message in request.messages[-HISTORY_LIMIT:]]
    try:
        async for text in openai_chat.stream_reply(INSTRUCTIONS, history):
            yield ServerSentEvent(event="token", data={"text": text})
    except openai_chat.ModelError as error:
        yield ServerSentEvent(
            event="error",
            data={"code": error.code, "message": error.message, "retryable": error.retryable},
        )
    else:
        yield ServerSentEvent(event="message_completed", data={})
