"""Answers from documents. The search is real, and the model is a script."""

import asyncio
import json
import logging

import pytest
from sqlalchemy import select

from app.adapters import openai_chat
from app.adapters.database import Message, ModelCall
from app.adapters.openai_chat import ModelError, TokenUsage
from app.orchestrator import chat
from app.orchestrator.chat import Evidence
from test_chat import events
from test_documents import empty_library  # noqa: F401
from test_ingestion import process
from test_search import BOOK


def tool(name="search_documents", **arguments):
    return {"type": "function_call", "call_id": "c1", "name": name, "arguments": json.dumps(arguments)}


def script(monkeypatch, *steps):
    """Each step is one request to the model. It gives text, or a list of tool calls."""
    requests, steps = [], list(steps)

    async def stream_reply(instructions, messages, **options):
        requests.append((list(messages), options))
        yield TokenUsage(1000, 0, 0, 10)
        for part in steps.pop(0):
            if isinstance(part, Exception):
                raise part
            yield part

    monkeypatch.setattr(openai_chat, "stream_reply", stream_reply)
    return requests


def ask(client, content="What does my book say about cats?", conversation_id=None):
    body = {"content": content, "conversation_id": conversation_id}
    return events(client.post("/api/v1/chat", json=body))


def outputs(requests):
    return [m["output"] for m in requests[-1][0] if m.get("type") == "function_call_output"]


def test_answers_with_a_checked_source(client, db, monkeypatch):
    process(client, BOOK)
    requests = script(
        monkeypatch,
        [[{"type": "reasoning", "id": "r"}, tool(query="cats sleep", top_k=1)]],
        ["Most of the day [S", "1]. Also wrong [S7]", "."],
    )
    (_, started), *others = ask(client)

    source = {"document": "book.pdf", "section": "Cats", "page_start": 1, "page_end": 1}
    assert others[0] == ("tool_started", {"name": "search_documents"})
    assert others[2][0] == "source" and source.items() <= others[2][1].items()
    assert "".join(data["text"] for event, data in others if event == "token") == "Most of the day [S1]. Also wrong ."
    assert others[-1] == ("message_completed", {})
    assert [m.get("type") for m in requests[1][0]] == [None, "reasoning", "function_call", "function_call_output"]
    [output] = outputs(requests[:2])
    assert output.startswith("[S1] book.pdf, chapter: Cats\nCats") and "page" not in output

    saved = client.get(f"/api/v1/conversations/{started['conversation_id']}").json()["messages"][1]
    assert saved["sources"] == [source]
    assert len(db.execute(select(ModelCall.id).where(ModelCall.model == "gpt-6-luna")).all()) == 2



def test_follow_up_can_use_old_and_new_sources(client, db, monkeypatch):
    process(client, BOOK)
    requests = script(
        monkeypatch,
        [[tool(query="cats sleep", top_k=1)]], ["Cats sleep [S1]"],
        [[tool(query="HTTPServer", top_k=1)]], ["Servers listen [S2]"],
        ["Cats [S1] and servers [S2]"],
        [[tool(query="cats sleep", top_k=1)]], ["Servers [S2], cats [S5]"],
    )
    chat_id = ask(client)[0][1]["conversation_id"]
    for question in ("And servers?", "Both?", "Again?"):
        ask(client, question, chat_id)

    search = {"type": "function", "name": "search_documents"}
    assert [options["tool_choice"] for _, options in requests[:4]] == ["auto", "auto", search, "auto"]
    assert [m["content"] for m in requests[4][0] if m["role"] == "assistant"] == ["Cats sleep [S1]", "Servers listen [S2]"]
    answers = client.get(f"/api/v1/conversations/{chat_id}").json()["messages"][1::2]
    assert [(m["content"], [s["section"] for s in m["sources"]]) for m in answers] == [
        ("Cats sleep [S1]", ["Cats"]),
        ("Servers listen [S1]", ["Servers"]),
        ("Cats [S1] and servers [S2]", ["Cats", "Servers"]),
        ("Servers [S1], cats [S2]", ["Servers", "Cats"]),
    ]


def test_general_question_needs_no_search(client, db, monkeypatch):
    requests = script(monkeypatch, ["Hi"])
    assert [event for event, _ in ask(client)] == ["message_started", "token", "message_completed"]
    names = [tool["name"] for tool in requests[0][1]["tools"]]
    assert names == ["list_documents", "get_outline", "search_documents"]


def test_stops_after_three_searches_and_six_steps(client, db, monkeypatch):
    process(client, BOOK)
    requests = script(monkeypatch, *[[[tool(query="cats")]]] * 5, ["Enough."])
    assert ask(client)[-1][0] == "message_completed"

    assert [options["tool_choice"] for _, options in requests] == ["auto"] * 5 + ["none"]
    assert len({options["deadline"] for _, options in requests}) == 1
    assert ["last search" in output for output in outputs(requests)] == [False] * 3 + [True] * 2
    calls = db.scalars(select(ModelCall.model).where(ModelCall.input_tokens == 1000)).all()
    assert calls.count("text-embedding-3-small") == 3


@pytest.mark.parametrize(
    "call, output",
    [
        ({**tool(), "arguments": "{"}, "not valid JSON"),
        ({**tool(), "arguments": "[]"}, "must be a JSON object"),
        (tool("delete_documents"), "delete_documents"),
        (tool(query=""), "query"),
        (tool("get_outline", document_id=5), "does not exist"),
        (tool(query="cats"), "No passages found."),
        (tool("list_documents"), "[]"),
    ],
)
def test_wrong_calls_go_back_to_the_model(client, db, monkeypatch, call, output):
    requests = script(monkeypatch, [[call]], ["Sorry."])
    assert ask(client)[-1][0] == "message_completed"
    assert output in outputs(requests)[0]


def test_error_after_a_search_keeps_the_text_and_sources(client, db, monkeypatch):
    process(client, BOOK)
    error = ModelError("timeout", "Slow.", True)
    script(monkeypatch, ["Wait.", [tool(query="cats")]], ["Cats sleep [S1]", error])
    assert ask(client)[-1][1]["code"] == "timeout"

    [answer] = db.execute(select(Message.content, Message.status, Message.sources).where(Message.role == "assistant"))
    assert (answer.content, answer.status, len(answer.sources)) == ("Wait.\n\nCats sleep [S1]", "incomplete", 1)


def passage(number, size=10):
    return {"document": f"{number}.pdf", "section": None, "page_start": number, "page_end": number, "text": "x" * size}


def test_every_split_of_a_citation_gives_the_same_text(caplog):
    answer = "a[1] b [S3][S1], c [S3, S1; S9] [Sum] d ["
    for size in range(1, len(answer) + 1):
        evidence = Evidence([])
        evidence.add([passage(n) for n in range(1, 4)])
        parts = [evidence.check(answer[i : i + size]) for i in range(0, len(answer), size)]
        assert "".join(parts) + evidence.rest() == "a[1] b [S1][S2], c [S1][S2] [Sum] d ["
        assert [source["page_start"] for source in evidence.sources] == [3, 1]
    assert "citation removed" in caplog.text


def test_evidence_has_a_limit_and_no_duplicates():
    evidence = Evidence([])
    assert evidence.add([passage(n, 10_000) for n in range(1, 6)]).count("[S") == 3
    assert evidence.add([passage(2, 10_000)]).startswith("[S2] ")
    assert "no space" in evidence.add([passage(9, 10_000)])
