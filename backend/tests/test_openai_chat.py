"""Run the real OpenAI SDK against fake HTTP answers. No request leaves the machine."""

import asyncio
import json

import httpx2
import pytest
from openai import AsyncOpenAI, DefaultAsyncHttpxClient

from app.adapters import openai_chat
from app.adapters.openai_chat import ModelError, stream_reply


def delta(text):
    return {"type": "response.output_text.delta", "delta": text}


def ask(events=(), status=200, error=None):
    """Return the pieces, the ModelError code or None, and the request body."""
    seen = {}

    def answer(request):
        seen.update(json.loads(request.content))
        if status != 200:
            return httpx2.Response(status, json={"error": error or {"message": "secret"}})
        body = "".join(f"event: {e['type']}\ndata: {json.dumps(e)}\n\n" for e in events)
        return httpx2.Response(200, text=body, headers={"content-type": "text/event-stream"})

    async def run():
        http = DefaultAsyncHttpxClient(transport=httpx2.MockTransport(answer))
        client = AsyncOpenAI(api_key="test", http_client=http, max_retries=0)
        pieces = []
        try:
            async for piece in stream_reply("Be Athena", [{"role": "user", "content": "Hi"}], client):
                pieces.append(piece)
        except ModelError as model_error:
            return pieces, model_error.code
        return pieces, None

    return *asyncio.run(run()), seen


def test_streams_text_until_completed():
    done = {"type": "response.completed", "response": {"model": "m", "usage": None}}

    pieces, code, request = ask([delta("Hel"), delta("lo"), done])

    assert (pieces, code) == (["Hel", "lo"], None)
    assert request["store"] is False
    assert request["instructions"] == "Be Athena"


@pytest.mark.parametrize(
    ("last_event", "expected"),
    [
        ([], "interrupted"),
        ([{"type": "response.incomplete", "response": {}}], "incomplete"),
        ([{"type": "response.failed", "response": {}}], "unavailable"),
        ([{"type": "error", "message": "x", "code": "server_error"}], "unavailable"),
    ],
)
def test_unfinished_answer_is_an_error(last_event, expected):
    pieces, code, _ = ask([delta("Hel"), *last_event])

    assert (pieces, code) == (["Hel"], expected)


@pytest.mark.parametrize(
    ("status", "error", "expected"),
    [
        (401, None, "invalid_key"),
        (429, None, "rate_limit"),
        (429, {"message": "x", "code": "insufficient_quota"}, "no_credit"),
        (404, None, "rejected"),
        (500, None, "unavailable"),
    ],
)
def test_explains_openai_errors(status, error, expected, caplog):
    _, code, _ = ask(status=status, error=error)

    assert code == expected
    assert "secret" not in caplog.text


def test_stops_at_the_time_limit(monkeypatch):
    monkeypatch.setattr(openai_chat, "TIME_LIMIT_SECONDS", 0)

    assert ask([delta("Hi")])[1] == "timeout"
