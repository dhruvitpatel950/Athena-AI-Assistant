from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.api.auth import CurrentUser
from app.services import conversations

router = APIRouter(prefix="/api/v1/conversations")


class ConversationSummary(BaseModel):
    id: int
    title: str


class Source(BaseModel):
    document: str
    section: str | None
    page_start: int
    page_end: int


class Message(BaseModel):
    role: Literal["user", "assistant"]
    content: str
    status: Literal["complete", "incomplete"]
    sources: list[Source]


class Conversation(ConversationSummary):
    messages: list[Message]


@router.get("")
async def list_conversations(user: CurrentUser) -> list[ConversationSummary]:
    return await conversations.list_all(user.id)


@router.get("/{conversation_id}")
async def get_conversation(conversation_id: int, user: CurrentUser) -> Conversation:
    try:
        return await conversations.get(user.id, conversation_id)
    except conversations.NotFound:
        raise HTTPException(404, "This chat does not exist.") from None


@router.delete("/{conversation_id}", status_code=204)
async def delete_conversation(conversation_id: int, user: CurrentUser) -> None:
    try:
        await conversations.remove(user.id, conversation_id)
    except conversations.NotFound:
        raise HTTPException(404, "This chat does not exist.") from None
