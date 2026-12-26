import json

import pytest

from app.adapters import openai_chat

HELLO = {"content": "Hello"}


def events(response):
    """Return the (event, data) pairs of an event stream."""
    blocks = [block.split("\n") for block in response.text.strip().split("\n\n")]
    return [(e.removeprefix("event: "), json.loads(d.removeprefix("data: "))) for e, d in blocks]


def fake_model(monkeypatch, *pieces, error=None):
    calls = []

    async def stream_reply(instructions, messages, **options):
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
    (started, data), *others = events(response)
    assert started == "message_started" and data["conversation_id"] > 0
    assert others == [
        ("token", {"text": "Hi"}),
        ("token", {"text": "\nthere"}),
        ("message_completed", {}),
    ]


def test_keeps_partial_answer_and_reports_error(client, monkeypatch):
    fake_model(monkeypatch, "Hi", error=openai_chat.ModelError("timeout", "Too slow.", True))

    assert events(client.post("/api/v1/chat", json=HELLO))[1:] == [
        ("token", {"text": "Hi"}),
        ("error", {"code": "timeout", "message": "Too slow.", "retryable": True}),
    ]


def test_reports_missing_key(client):
    [_, (event, data)] = events(client.post("/api/v1/chat", json=HELLO))

    assert (event, data["code"]) == ("error", "no_key")


@pytest.mark.parametrize(
    "body", [{}, {"content": ""}, {"content": " \n"}, {"content": "a\0b"}, {"content": "a" * 50_001}]
)
def test_rejects_bad_messages(client, body):
    assert client.post("/api/v1/chat", json=body).status_code == 422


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
