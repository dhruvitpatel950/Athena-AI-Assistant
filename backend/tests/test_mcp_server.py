"""Use the tools through a real MCP client in the same process."""

import asyncio
import logging

import pytest
from qdrant_client import QdrantClient
from sqlalchemy import insert, select, update

from app.adapters import openai_embeddings, search_index
from app.adapters.database import Document, ModelCall, User
from app.adapters.openai_chat import ModelError
from app.mcp_server import server
from app.services import documents
from test_documents import empty_library  # noqa: F401
from test_ingestion import process
from test_search import BOOK


def call(name, user_id=1, **arguments):
    result = asyncio.run(server.call_tool(user_id, name, arguments))
    return result.structured_content if result.is_error else result.structured_content["result"]


@pytest.fixture
def book(client, db):
    return process(client, BOOK)["id"]


def test_tools_only_read_and_never_ask_for_the_user():
    tools = {tool.name: tool for tool in asyncio.run(server.server.list_tools())}

    assert {name: list(tool.input_schema["properties"]) for name, tool in tools.items()} == {
        "list_documents": [],
        "get_outline": ["document_id"],
        "search_documents": ["query", "document_id", "section_id", "top_k"],
    }
    assert all(tool.annotations.read_only_hint and tool.description for tool in tools.values())


def test_finds_a_passage_in_a_chapter(book):
    [document] = call("list_documents")
    assert (document["id"], document["status"], document["page_count"]) == (book, "ready", 3)
    outline = call("get_outline", document_id=book)
    assert [(section["title"], section["page_start"]) for section in outline] == [
        ("Cats", 1), ("Tables", 2), ("Servers", 3),
    ]

    assert len(call("search_documents", query="cats")) == 3
    assert len(call("search_documents", query="cats", top_k=1)) == 1
    [passage] = call("search_documents", query="cats", document_id=book, section_id=outline[1]["id"])
    assert "select_related" in passage.pop("text")
    assert passage == {
        "document_id": book, "document": "book.pdf", "section": "Tables", "page_start": 2, "page_end": 2,
    }


def test_users_never_see_the_documents_of_each_other(client, db, book):
    other = db.scalar(insert(User).values(display_name="Other").returning(User.id))

    async def both():
        calls = [server.call_tool(user, "list_documents", {"user_id": 1}) for user in (1, other) * 5]
        return [len(result.structured_content["result"]) for result in await asyncio.gather(*calls)]

    assert asyncio.run(both()) == [1, 0] * 5
    section = call("get_outline", document_id=book)[0]["id"]
    assert call("search_documents", other, query="cats") == []
    assert call("get_outline", other, document_id=book)["code"] == "not_found"
    assert call("search_documents", other, query="cats", document_id=book)["code"] == "not_found"
    assert call("search_documents", other, query="cats", document_id=book, section_id=section)["code"] == "not_found"
    assert set(db.scalars(select(ModelCall.user_id).order_by(ModelCall.id.desc()).limit(1))) == {other}


def test_fails_without_a_user(book):
    async def direct():
        async with server.Client(server.server) as client:
            return await client.call_tool("list_documents", {})

    assert asyncio.run(direct()).structured_content["code"] == "failed"


def test_wrong_ids_are_errors_and_not_empty_results(book, db):
    calls = len(db.execute(select(ModelCall.id)).all())
    assert call("search_documents", query="cats", document_id=book + 1)["code"] == "not_found"
    assert call("search_documents", query="cats", document_id=book, section_id=10**9)["code"] == "not_found"
    assert call("search_documents", query="cats", section_id=1)["code"] == "not_found"
    db.execute(update(Document).values(status="processing"))
    assert call("search_documents", query="cats", document_id=book)["code"] == "not_ready"
    assert len(db.execute(select(ModelCall.id)).all()) == calls  # nothing was paid


@pytest.mark.parametrize(
    "arguments",
    [{}, {"query": ""}, {"query": "x" * 1001}, {"query": "a", "top_k": 21}, {"query": "a", "document_id": 2**63}],
)
def test_rejects_wrong_arguments(db, arguments):
    result = asyncio.run(server.call_tool(1, "search_documents", arguments))
    assert result.is_error
    assert db.scalar(select(ModelCall.id)) is None


def test_query_without_words(book):
    assert len(call("search_documents", query="?!")) == 3


def test_errors_are_explained_without_private_text(book, monkeypatch, caplog):
    caplog.set_level(logging.INFO, logger="app.mcp_server.server")

    async def limited(texts):
        raise ModelError("rate_limit", "Wait.", True)

    async def broken(user_id):
        raise ValueError("private text")

    with monkeypatch.context() as patch:
        patch.setattr(openai_embeddings, "embed", limited)
        assert call("search_documents", query="secret cats") == {
            "code": "rate_limit", "message": "Wait.", "retryable": True,
        }
    with monkeypatch.context() as patch:
        patch.setattr(search_index, "client", QdrantClient(url="http://localhost:1", check_compatibility=False))
        assert call("search_documents", query="secret cats")["code"] == "no_search"
    with monkeypatch.context() as patch:
        patch.setattr(documents, "list_all", broken)
        assert call("list_documents") == {"code": "failed", "message": "The tool failed.", "retryable": False}

    assert "tool=search_documents outcome=rate_limit" in caplog.text
    assert "secret" not in caplog.text and "private" not in caplog.text
