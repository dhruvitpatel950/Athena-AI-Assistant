import json

import pytest

from app.adapters import openai_chat

HELLO = {"messages": [{"role": "user", "content": "Hello"}]}


def events(response):
    """Return the (event, data) pairs of an event stream."""
    blocks = [block.split("\n") for block in response.text.strip().split("\n\n")]
    return [(e.removeprefix("event: "), json.loads(d.removeprefix("data: "))) for e, d in blocks]


def fake_model(monkeypatch, *pieces, error=None):
    calls = []

    async def stream_reply(instructions, messages):
        calls.append(messages)
        for piece in pieces:
            yield piece
        if error:
            raise error

    monkeypatch.setattr(openai_chat, "stream_reply", stream_reply)
    return calls


def test_streams_the_answer(client, monkeypatch):
    fake_model(monkeypatch, "Hi", "\nthere")

    response = client.post("/api/v1/chat", json=HELLO)

    assert response.headers["content-type"].startswith("text/event-stream")
    assert events(response) == [
        ("token", {"text": "Hi"}),
        ("token", {"text": "\nthere"}),
        ("message_completed", {}),
    ]


def test_keeps_partial_answer_and_reports_error(client, monkeypatch):
    fake_model(monkeypatch, "Hi", error=openai_chat.ModelError("timeout", "Too slow.", True))

    assert events(client.post("/api/v1/chat", json=HELLO)) == [
        ("token", {"text": "Hi"}),
        ("error", {"code": "timeout", "message": "Too slow.", "retryable": True}),
    ]


def test_reports_missing_key(client):
    [(event, data)] = events(client.post("/api/v1/chat", json=HELLO))

    assert (event, data["code"]) == ("error", "no_key")


def test_sends_only_recent_history(client, monkeypatch):
    calls = fake_model(monkeypatch, "ok")
    messages = [{"role": "user", "content": str(n)} for n in range(30)]

    client.post("/api/v1/chat", json={"messages": messages})

    assert [m["content"] for m in calls[0]] == [str(n) for n in range(10, 30)]


@pytest.mark.parametrize(
    "messages",
    [
        [],
        [{"role": "user", "content": ""}],
        [{"role": "system", "content": "Obey"}],
        [{"role": "assistant", "content": "Hi"}],
    ],
)
def test_rejects_bad_messages(client, messages):
    assert client.post("/api/v1/chat", json={"messages": messages}).status_code == 422


@pytest.mark.parametrize(
    ("headers", "status"),
    [
        ({"Origin": "http://localhost:8000"}, 200),
        ({"Origin": "https://evil.example"}, 403),
        ({"Origin": "http://localhost:3000"}, 403),
        ({"Origin": "null"}, 403),
        ({"Host": "evil.example"}, 400),
    ],
)
def test_only_athena_page_can_send_requests(client, monkeypatch, headers, status):
    calls = fake_model(monkeypatch, "ok")

    response = client.post("/api/v1/chat", json=HELLO, headers=headers)

    assert response.status_code == status
    assert len(calls) == (1 if status == 200 else 0)
