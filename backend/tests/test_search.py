"""Search with a real Qdrant. Only the vectors are fake."""

import asyncio
import json

import httpx2
import pytest
from openai import AsyncOpenAI, DefaultAsyncHttpxClient
from pydantic import SecretStr
from qdrant_client import QdrantClient
from sqlalchemy import insert, select, update

from app.adapters import openai_embeddings, search_index
from app.adapters.database import Chunk, Document, ModelCall, User
from app.adapters.openai_chat import ModelError, TokenUsage
from app.adapters.openai_embeddings import embed  # the real one, before the tests replace it
from app.core.config import settings
from app.services import documents
from app.services.knowledge import ingestion, search
from app.services.knowledge.embedding import embed as embed_and_save_cost
from test_documents import DOCUMENTS, empty_library, upload  # noqa: F401
from test_ingestion import make_pdf, process

BOOK = make_pdf(
    [
        [(10, "Cats sleep for most of the day.")],
        [(10, "Call select_related to join the tables.")],
        [(10, "The HTTPServer class listens on a port.")],
    ],
    [("Cats", 1), ("Tables", 2), ("Servers", 3)],
)


def find(query, user_id=1):
    return [chunk.page_start for chunk in asyncio.run(search.find(user_id, query))]


def points():
    return search_index.client.count("athena-test").count


def test_finds_the_page_and_saves_the_cost(client, db):
    assert process(client, BOOK)["status"] == "ready"

    assert find("How long do cats sleep?")[0] == 1
    calls = db.execute(select(ModelCall.user_id, ModelCall.model, ModelCall.input_tokens, ModelCall.paid_usd)).all()
    assert [(*call[:3], float(call.paid_usd)) for call in calls] == [
        (1, "text-embedding-3-small", 3000, 0.00006),
        (1, "text-embedding-3-small", 1000, 0.00002),
    ]


@pytest.mark.parametrize(
    "query, page",
    [("select_related", 2), ("what does select_related do in a long question", 2), ("server", 3)],
)
def test_finds_exact_words_when_the_meaning_does_not_help(client, db, monkeypatch, query, page):
    process(client, BOOK)

    async def same_vector(texts):
        return [[1.0] * openai_embeddings.DIMENSIONS for _ in texts], TokenUsage(1, 0, 0, 0)

    monkeypatch.setattr(openai_embeddings, "embed", same_vector)
    [vector] = asyncio.run(embed_and_save_cost(1, [query]))
    words = search_index.models.TextQuery(text=query)
    best = search_index.client.query_points("athena-test", query=words, using="text").points[0].id
    assert best in search_index.find(vector, query, user_id=1)
    assert db.scalar(select(Chunk.page_start).where(Chunk.id == best)) == page


def test_finds_only_ready_documents_of_the_user(client, db):
    process(client, BOOK)
    other = db.scalar(insert(User).values(display_name="Other").returning(User.id))
    assert find("cats", user_id=other) == []

    db.execute(update(Document).values(status="processing"))
    assert find("cats") == []
    db.execute(update(Document).values(status="ready", user_id=other))
    assert find("cats") == []  # Qdrant still has the old owner


def test_search_in_an_empty_library(client, db):
    assert find("cats") == []


def test_delete_and_process_again_leave_no_old_points(client, db):
    document = process(client, BOOK)
    db.execute(update(Document).values(status="uploaded"))
    process(client, BOOK)
    assert points() == 3

    client.delete(f"{DOCUMENTS}/{document['id']}")
    assert points() == 0


def test_document_deleted_during_the_embedding_leaves_no_points(client, db, monkeypatch):
    document_id = upload(client, BOOK).json()["id"]
    real = openai_embeddings.embed

    async def delete_first(texts):
        await documents.remove(1, document_id)
        return await real(texts)

    monkeypatch.setattr(openai_embeddings, "embed", delete_first)
    assert asyncio.run(ingestion.process_next())
    assert (client.get(DOCUMENTS).json(), points()) == ([], 0)


def test_embedding_error_is_shown_and_can_be_repaired(client, db, monkeypatch):
    async def no_key(texts):
        raise ModelError("no_key", "No API key is set.", False)

    with monkeypatch.context() as patch:
        patch.setattr(openai_embeddings, "embed", no_key)
        document = process(client, BOOK)
    assert (document["status"], document["error_message"]) == ("failed", "No API key is set.")
    assert db.scalar(select(ModelCall.id)) is None  # not charged

    assert client.post(f"{DOCUMENTS}/{document['id']}/retry").status_code == 204
    assert process(client, BOOK)["status"] == "ready"


def test_waits_when_the_search_index_is_down(client, db, monkeypatch):
    document_id = upload(client, BOOK).json()["id"]
    down = QdrantClient(url="http://localhost:1", check_compatibility=False)
    with monkeypatch.context() as patch:
        patch.setattr(search_index, "client", down)
        with pytest.raises(search_index.SearchIndexError):
            asyncio.run(ingestion.process_next())
        assert client.delete(f"{DOCUMENTS}/{document_id}").status_code == 503

    assert db.execute(select(Document.status, Document.attempt_count)).all() == [("uploaded", 0)]
    assert db.scalar(select(ModelCall.id)) is None
    assert client.delete(f"{DOCUMENTS}/{document_id}").status_code == 204


def ask(status, body):
    """Run the real OpenAI SDK against a fake HTTP answer. No request leaves the machine."""
    seen = {}

    def answer(request):
        seen.update(json.loads(request.content))
        return httpx2.Response(status, json=body)

    http = DefaultAsyncHttpxClient(transport=httpx2.MockTransport(answer))
    client = AsyncOpenAI(api_key="test", http_client=http, max_retries=0)
    return asyncio.run(embed(["a", "b"], client)), seen


def test_embedding_request():
    data = [{"object": "embedding", "index": i, "embedding": [i, 1.0]} for i in range(2)]
    usage = {"prompt_tokens": 7, "total_tokens": 7}
    result, request = ask(200, {"object": "list", "model": "m", "data": data, "usage": usage})

    assert result == ([[0, 1.0], [1, 1.0]], TokenUsage(7, 0, 0, 0))
    assert (request["model"], request["input"]) == ("text-embedding-3-small", ["a", "b"])


@pytest.mark.parametrize("status, code", [(400, "rejected"), (401, "invalid_key"), (500, "unavailable")])
def test_embedding_errors_keep_the_text_secret(status, code):
    with pytest.raises(ModelError) as raised:
        ask(status, {"error": {"message": "secret"}})
    assert raised.value.code == code
    assert "secret" not in raised.value.message and "CHAT_MODEL" not in raised.value.message


def test_embedding_needs_a_key(monkeypatch):
    monkeypatch.setattr(settings, "openai_api_key", SecretStr(""))
    with pytest.raises(ModelError, match="OPENAI_API_KEY"):
        asyncio.run(embed(["a"]))
