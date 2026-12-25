from dataclasses import dataclass

from sqlalchemy import delete, func, insert, select, update

from app.adapters import database
from app.adapters.database import conversations, messages

OWNER_ID = 1  # the built-in user, until Athena has a login
TITLE_LENGTH = 80
# shortcut: older messages are forgotten, replace with a token limit when long chats need it
HISTORY_LIMIT = 20


class NotFound(Exception):
    pass


@dataclass
class Turn:
    conversation_id: int
    answer_id: int
    history: list[dict[str, str]]


def _owned(conversation_id: int):
    return (conversations.c.id == conversation_id) & (conversations.c.user_id == OWNER_ID)


async def start_turn(conversation_id: int | None, question: str | None) -> Turn:
    """Save the question and an empty answer. Without a question, answer the last one again."""
    async with database.engine.begin() as connection:
        if conversation_id is None:
            title = " ".join(question.split())[:TITLE_LENGTH]
            conversation_id = await connection.scalar(
                insert(conversations)
                .values(user_id=OWNER_ID, title=title)
                .returning(conversations.c.id)
            )
        elif not await connection.scalar(
            update(conversations)
            .where(_owned(conversation_id))
            .values(updated_at=func.now())
            .returning(conversations.c.id)
        ):
            raise NotFound

        in_conversation = messages.c.conversation_id == conversation_id
        if question is None:
            last_question = select(func.max(messages.c.id)).where(
                in_conversation, messages.c.role == "user"
            )
            await connection.execute(
                delete(messages).where(
                    in_conversation, messages.c.id > last_question.scalar_subquery()
                )
            )
        else:
            await connection.execute(
                insert(messages).values(
                    conversation_id=conversation_id,
                    role="user",
                    content=question,
                    status="complete",
                )
            )
        # Saved now, so a retry can remove it and a late save cannot bring the old answer back.
        answer_id = await connection.scalar(
            insert(messages)
            .values(
                conversation_id=conversation_id, role="assistant", content="", status="incomplete"
            )
            .returning(messages.c.id)
        )
        recent = await connection.execute(
            select(messages.c.role, messages.c.content)
            .where(in_conversation, messages.c.content != "")
            .order_by(messages.c.id.desc())
            .limit(HISTORY_LIMIT)
        )
        history = [dict(row) for row in recent.mappings()][::-1]
    return Turn(conversation_id, answer_id, history)


async def save_answer(answer_id: int, content: str, complete: bool) -> None:
    async with database.engine.begin() as connection:
        await connection.execute(
            update(messages)
            .where(messages.c.id == answer_id)
            .values(
                content=content.replace("\0", ""),  # PostgreSQL cannot store this character
                status="complete" if complete else "incomplete",
            )
        )


async def list_all() -> list[dict]:
    """Return the conversations, last used first."""
    async with database.engine.connect() as connection:
        rows = await connection.execute(
            select(conversations.c.id, conversations.c.title)
            .where(conversations.c.user_id == OWNER_ID)
            .order_by(conversations.c.updated_at.desc(), conversations.c.id.desc())
        )
        return [dict(row) for row in rows.mappings()]


async def get(conversation_id: int) -> dict:
    async with database.engine.connect() as connection:
        found = await connection.execute(
            select(conversations.c.id, conversations.c.title).where(_owned(conversation_id))
        )
        conversation = found.mappings().one_or_none()
        if not conversation:
            raise NotFound
        rows = await connection.execute(
            select(messages.c.role, messages.c.content, messages.c.status)
            .where(messages.c.conversation_id == conversation_id)
            .order_by(messages.c.id)
        )
        return {**conversation, "messages": [dict(row) for row in rows.mappings()]}


async def remove(conversation_id: int) -> None:
    """Delete a conversation. The database deletes its messages too, but keeps the costs."""
    async with database.engine.begin() as connection:
        deleted = await connection.execute(delete(conversations).where(_owned(conversation_id)))
        if not deleted.rowcount:
            raise NotFound
