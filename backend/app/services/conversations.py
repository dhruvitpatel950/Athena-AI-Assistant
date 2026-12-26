import re
from collections.abc import Sequence
from dataclasses import dataclass

from sqlalchemy.orm import selectinload
from sqlmodel import delete, func, select, update

from app.adapters import database
from app.adapters.database import Conversation, Message

TITLE_LENGTH = 80
# shortcut: older messages are forgotten, replace with a token limit when long chats need it
HISTORY_LIMIT = 20
CITATION = re.compile(r"\[S(\d+)\]")


class NotFound(Exception):
    pass


@dataclass
class Turn:
    conversation_id: int
    answer_id: int
    history: list[dict[str, str]]
    sources: list[dict]  # [S1] in the history is the first one


def _owned(user_id: int, conversation_id: int):
    return (Conversation.id == conversation_id) & (Conversation.user_id == user_id)


async def start_turn(user_id: int, conversation_id: int | None, question: str | None) -> Turn:
    """Save the question and an empty answer. Without a question, answer the last one again."""
    async with database.session() as session:
        if conversation_id is None:
            title = " ".join(question.split())[:TITLE_LENGTH]
            conversation = Conversation(user_id=user_id, title=title)
            session.add(conversation)
            await session.flush()  # PostgreSQL creates the ID here
            conversation_id = conversation.id
        else:
            found = await session.exec(
                update(Conversation).where(_owned(user_id, conversation_id)).values(updated_at=func.now())
            )
            if not found.rowcount:
                raise NotFound

        in_conversation = Message.conversation_id == conversation_id
        if question is None:
            last_question = select(func.max(Message.id)).where(
                in_conversation, Message.role == "user"
            )
            await session.exec(
                delete(Message).where(in_conversation, Message.id > last_question.scalar_subquery())
            )
        else:
            session.add(
                Message(
                    conversation_id=conversation_id,
                    role="user",
                    content=question,
                    status="complete",
                )
            )
            await session.flush()  # the question must get a lower ID than the answer
        # Saved now, so a retry can remove it and a late save cannot bring the old answer back.
        answer = Message(
            conversation_id=conversation_id, role="assistant", content="", status="incomplete"
        )
        session.add(answer)
        recent = await session.exec(
            select(Message)
            .where(in_conversation, Message.content != "")
            .order_by(Message.id.desc())
            .limit(HISTORY_LIMIT)
        )
        history, sources = [], []
        for message in reversed(recent.all()):
            # Each answer starts at [S1], but the model needs a different ID for each source.
            content = CITATION.sub(
                lambda match: f"[S{int(match[1]) + len(sources)}]" if message.sources else match[0],
                message.content,
            )
            history.append({"role": message.role, "content": content})
            sources += message.sources
        await session.commit()
        return Turn(conversation_id, answer.id, history, sources)


async def save_answer(answer_id: int, content: str, complete: bool, sources: list[dict]) -> None:
    async with database.session() as session:
        # An update, not a loaded object: a retry can delete this answer at the same time.
        await session.exec(
            update(Message)
            .where(Message.id == answer_id)
            .values(
                content=content.replace("\0", ""),  # PostgreSQL cannot store this character
                status="complete" if complete else "incomplete",
                sources=sources,
            )
        )
        await session.commit()


async def list_all(user_id: int) -> Sequence[Conversation]:
    """Return the conversations, last used first."""
    async with database.session() as session:
        found = await session.exec(
            select(Conversation)
            .where(Conversation.user_id == user_id)
            .order_by(Conversation.updated_at.desc(), Conversation.id.desc())
        )
        return found.all()


async def get(user_id: int, conversation_id: int) -> Conversation:
    """Return the conversation with its messages."""
    async with database.session() as session:
        found = await session.exec(
            select(Conversation)
            .where(_owned(user_id, conversation_id))
            .options(selectinload(Conversation.messages))
        )
        conversation = found.one_or_none()
        if not conversation:
            raise NotFound
        return conversation


async def remove(user_id: int, conversation_id: int) -> None:
    """Delete a conversation. The database deletes its messages too, but keeps the costs."""
    async with database.session() as session:
        deleted = await session.exec(delete(Conversation).where(_owned(user_id, conversation_id)))
        if not deleted.rowcount:
            raise NotFound
        await session.commit()
