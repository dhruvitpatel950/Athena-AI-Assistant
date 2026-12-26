"""Run the real OpenAI SDK against fake HTTP answers. No request leaves the machine."""

import asyncio
import json

import httpx2
import pytest
from openai import AsyncOpenAI, DefaultAsyncHttpxClient
from pydantic import SecretStr

from app.adapters import openai_chat
from app.adapters.openai_chat import ModelError, TokenUsage, stream_reply
from app.core.config import settings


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


@pytest.mark.parametrize(
    ("status", "expected"), [("completed", None), ("incomplete", "incomplete")]
)
def test_reports_token_usage(status, expected):
    usage = {
        "input_tokens": 2000,
        "input_tokens_details": {"cached_tokens": 1500, "cache_write_tokens": 300},
        "output_tokens": 50,
    }
    last = {"type": f"response.{status}", "response": {"model": "m", "usage": usage}}

    pieces, code, request = ask([delta("Hi"), last])

    assert (pieces, code) == (["Hi", TokenUsage(2000, 1500, 300, 50)], expected)
    assert request["service_tier"] == "default"


def test_returns_tool_calls_with_the_reasoning():
    call = {"type": "function_call", "id": "f", "call_id": "c", "name": "search", "arguments": "{}"}
    items = [{"type": "reasoning", "id": "r", "summary": [], "encrypted_content": "x"}, call]
    done = {"type": "response.completed", "response": {"model": "m", "usage": None}}
    pieces, code, request = ask([*({"type": "response.output_item.done", "item": i} for i in items), done])

    assert (pieces, code) == ([items], None)
    assert request["include"] == ["reasoning.encrypted_content"]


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
        (429, {"message": "x", "code": "credit_balance_exhausted"}, "no_credit"),
        (429, {"message": "x", "code": "project_spend_limit_exceeded"}, "no_credit"),
        (429, {"message": "x", "code": "rate_limit_exceeded"}, "rate_limit"),
        (402, None, "no_credit"),
        (404, None, "rejected"),
        (500, None, "unavailable"),
    ],
)
def test_explains_openai_errors(status, error, expected, caplog):
    _, code, _ = ask(status=status, error=error)

    assert code == expected
    assert "secret" not in caplog.text


@pytest.mark.parametrize(
    ("model", "key", "host"),
    [
        ("gpt-6-luna", "openai-key", "api.openai.com"),
        ("zai-org/GLM-5.3-Flash", "together-key", "api.together.ai"),
    ],
)
def test_each_key_goes_only_to_its_own_provider(monkeypatch, model, key, host):
    monkeypatch.setattr(settings, "chat_model", model)
    monkeypatch.setattr(settings, "openai_api_key", SecretStr("openai-key"))
    monkeypatch.setattr(settings, "together_api_key", SecretStr("together-key"))
    monkeypatch.setattr(settings, "together_base_url", "https://api.together.ai/v1")
    seen = []

    def answer(request):
        seen.append((request.url.host, request.headers["authorization"]))
        return httpx2.Response(401, json={"error": {"message": "x"}})

    def fake_client(**options):
        http = DefaultAsyncHttpxClient(transport=httpx2.MockTransport(answer))
        return AsyncOpenAI(**options, http_client=http)

    async def run():
        async for _ in stream_reply("", []):
            pass

    monkeypatch.setattr(openai_chat, "AsyncOpenAI", fake_client)
    with pytest.raises(ModelError):
        asyncio.run(run())

    assert seen == [(host, f"Bearer {key}")]


def test_stops_at_the_time_limit(monkeypatch):
    monkeypatch.setattr(openai_chat, "TIME_LIMIT_SECONDS", 0)

    assert ask([delta("Hi")])[1] == "timeout"
