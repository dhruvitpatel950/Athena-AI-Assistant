from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.services import conversations

router = APIRouter(prefix="/api/v1/conversations")


class ConversationSummary(BaseModel):
    id: int
    title: str


class Message(BaseModel):
    role: Literal["user", "assistant"]
    content: str
    status: Literal["complete", "incomplete"]


class Conversation(ConversationSummary):
    messages: list[Message]


@router.get("")
async def list_conversations() -> list[ConversationSummary]:
    return await conversations.list_all()


@router.get("/{conversation_id}")
async def get_conversation(conversation_id: int) -> Conversation:
    try:
        return await conversations.get(conversation_id)
    except conversations.NotFound:
        raise HTTPException(404, "This chat does not exist.") from None


@router.delete("/{conversation_id}", status_code=204)
async def delete_conversation(conversation_id: int) -> None:
    try:
        await conversations.remove(conversation_id)
    except conversations.NotFound:
        raise HTTPException(404, "This chat does not exist.") from None
