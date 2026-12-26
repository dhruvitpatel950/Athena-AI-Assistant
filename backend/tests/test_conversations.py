import asyncio

from sqlalchemy import insert, select, update
from sqlalchemy.ext.asyncio import create_async_engine
from test_chat import events, fake_model

from app.adapters import database, openai_chat
from app.adapters.database import Conversation, Message, ModelCall, User
from app.orchestrator import chat
from app.services import conversations as service

CONVERSATIONS = "/api/v1/conversations"


def send(client, content=None, conversation_id=None):
    """Send a message, or a retry when there is no content. Return the conversation ID."""
    body = {"content": content, "conversation_id": conversation_id}
    return events(client.post("/api/v1/chat", json=body))[0][1].get("conversation_id")


def saved(client, conversation_id):
    conversation = client.get(f"{CONVERSATIONS}/{conversation_id}").json()
    return [(m["role"], m["content"], m["status"]) for m in conversation["messages"]]


def test_saves_and_continues_a_conversation(client, monkeypatch, db):
    calls = fake_model(monkeypatch, "Hi", " there")
    chat_id = send(client, "Hello,\n  Athena")
    assert send(client, "More", chat_id) == chat_id

    assert calls[1] == [
        {"role": "user", "content": "Hello,\n  Athena"},
        {"role": "assistant", "content": "Hi there"},
        {"role": "user", "content": "More"},
    ]
    assert len(saved(client, chat_id)) == 4
    assert client.get(CONVERSATIONS).json() == [{"id": chat_id, "title": "Hello, Athena"}]


def test_sends_only_recent_history(client, monkeypatch, db):
    calls = fake_model(monkeypatch, "ok")
    chat_id = send(client, "0")
    for n in range(1, 12):
        send(client, str(n), chat_id)

    assert len(calls[-1]) == 20
    assert calls[-1][-1]["content"] == "11"


def test_last_used_conversation_is_first(client, monkeypatch, db):
    fake_model(monkeypatch, "ok")
    first, second = send(client, "a"), send(client, "b")
    send(client, "again", first)

    assert [c["id"] for c in client.get(CONVERSATIONS).json()] == [first, second]


def test_retry_replaces_the_incomplete_answer(client, monkeypatch, db):
    fake_model(monkeypatch, "Par", error=openai_chat.ModelError("timeout", "Slow.", True))
    chat_id = send(client, "Hello")
    assert saved(client, chat_id)[1] == ("assistant", "Par", "incomplete")

    calls = fake_model(monkeypatch, "Full")
    send(client, conversation_id=chat_id)

    assert calls == [[{"role": "user", "content": "Hello"}]]
    assert saved(client, chat_id) == [
        ("user", "Hello", "complete"),
        ("assistant", "Full", "complete"),
    ]


def test_question_is_kept_when_there_is_no_answer(client, monkeypatch, db):
    chat_id = send(client, "Hello")  # no key
    calls = fake_model(monkeypatch, "ok")
    send(client, "Next", chat_id)

    assert saved(client, chat_id)[0] == ("user", "Hello", "complete")
    assert [m["content"] for m in calls[0]] == ["Hello", "Next"]


def test_stopped_answer_keeps_its_text_but_not_after_a_retry(client, monkeypatch, db):
    async def stream_reply(instructions, history, **options):
        yield "Par"
        await asyncio.sleep(60)

    monkeypatch.setattr(openai_chat, "stream_reply", stream_reply)

    async def stop(retry_first):
        turn = await service.start_turn(1, None, "Hello")
        text = []

        async def read():
            async for part in chat.answer(turn, User(id=1, display_name="Asha")):
                text.append(part)

        reading = asyncio.create_task(read())
        while not text:
            await asyncio.sleep(0.01)
        if retry_first:
            await service.start_turn(1, turn.conversation_id, None)
        reading.cancel()
        await asyncio.wait([reading])
        return turn.conversation_id

    assert saved(client, asyncio.run(stop(False)))[1:] == [("assistant", "Par", "incomplete")]
    assert saved(client, asyncio.run(stop(True)))[1:] == [("assistant", "", "incomplete")]


def test_delete_removes_messages_but_keeps_costs(client, monkeypatch, db):
    fake_model(monkeypatch, "ok")
    chat_id = send(client, "Hello")

    assert client.delete(f"{CONVERSATIONS}/{chat_id}").status_code == 204
    assert client.delete(f"{CONVERSATIONS}/{chat_id}").status_code == 404
    assert client.get(f"{CONVERSATIONS}/{chat_id}").status_code == 404
    assert client.get(CONVERSATIONS).json() == []
    assert db.scalar(select(Message.id)) is None
    assert db.scalar(select(ModelCall.id)) is not None


def test_cannot_use_a_conversation_of_another_user(client, monkeypatch, db):
    calls = fake_model(monkeypatch, "ok")
    chat_id = send(client, "Secret")
    calls.clear()
    other = db.scalar(insert(User).values(display_name="Other").returning(User.id))
    db.execute(update(Conversation).values(user_id=other))

    assert client.get(CONVERSATIONS).json() == []
    assert client.get(f"{CONVERSATIONS}/{chat_id}").status_code == 404
    assert client.delete(f"{CONVERSATIONS}/{chat_id}").status_code == 404
    for content in ("Hello", None):
        body = {"content": content, "conversation_id": chat_id}
        [(event, data)] = events(client.post("/api/v1/chat", json=body))
        assert (event, data["code"]) == ("error", "not_found")
    assert calls == []
    assert db.scalars(select(Message.content)).all() == ["Secret", "ok"]


def test_other_websites_cannot_delete(client, monkeypatch, db):
    fake_model(monkeypatch, "ok")
    chat_id = send(client, "Hello")

    response = client.delete(
        f"{CONVERSATIONS}/{chat_id}", headers={"Origin": "https://evil.example"}
    )

    assert response.status_code == 403
    assert len(saved(client, chat_id)) == 2


def test_reports_an_answer_that_was_not_saved(client, monkeypatch, db, caplog):
    working, broken = database.engine, create_async_engine(
        database.engine.url.set(port=1), hide_parameters=True
    )

    async def stream_reply(instructions, history, **options):
        yield "Private answer"
        database.engine = broken

    monkeypatch.setattr(openai_chat, "stream_reply", stream_reply)
    try:
        event, data = events(client.post("/api/v1/chat", json={"content": "Hi"}))[-1]
        assert client.get(CONVERSATIONS).status_code == 503
    finally:
        database.engine = working

    assert (event, data["code"]) == ("error", "no_database")
    assert "Private" not in caplog.text
