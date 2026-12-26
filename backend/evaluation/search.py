"""Ask the 24 questions and search for 100 names, and count how often search is correct.

The first run sends the text of the three books to OpenAI (about one cent). Later runs send only
the questions and names. Add --again after a change to extraction, chunks, or the index.

Run it in backend/, with PostgreSQL, RustFS, and Qdrant: .venv/bin/python -m evaluation.search
"""

import asyncio
import json
import random
import re
import sys
from collections import defaultdict

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool
from sqlmodel import select

from app.adapters import database, files, search_index
from app.adapters.database import Chunk
from app.adapters.openai_embeddings import MAX_TEXTS
from app.services import costs, documents
from app.services.knowledge import ingestion, search
from app.services.knowledge.embedding import embed
from evaluation.check import FOLDER, download

USER = 1  # the migrations create this user
TOP = 5
# only_upper, HttpServer, or --set-upstream
NAME = r"(?<![\w-])(?:--[a-z]+(?:-[a-z]+)+|[A-Za-z]+(?:_[A-Za-z]+)+|[A-Z][a-z]+(?:[A-Z][a-z]+)+)(?![\w-])"


def use_own_storage() -> None:
    """Keep the books and their costs away from the real data."""
    server = create_engine(database.engine.url, isolation_level="AUTOCOMMIT")
    with server.connect() as connection:
        if not connection.scalar(text("SELECT 1 FROM pg_database WHERE datname = 'athena_evaluation'")):
            connection.execute(text("CREATE DATABASE athena_evaluation"))
    database.engine = create_async_engine(
        database.engine.url.set(database="athena_evaluation"), poolclass=NullPool
    )
    command.upgrade(Config(toml_file="pyproject.toml"), "head")
    files.BUCKET = search_index.COLLECTION = "athena-evaluation"


async def add_books(books: dict) -> dict[str, int]:
    """Return the document ID of each book."""
    if "--again" in sys.argv:
        for document in await documents.list_all(USER):
            await documents.remove(USER, document.id)
    ids = {}
    for name, book in books.items():
        path = download(name, **book)
        with path.open("rb") as file:
            document, _ = await documents.add(USER, path.name, path.stat().st_size, file)
        if document.status == "failed":
            await documents.retry(USER, document.id)
        ids[name] = document.id
    while await ingestion.process_next():
        pass
    if failed := [d.error_message for d in await documents.list_all(USER) if d.status != "ready"]:
        raise SystemExit(f"A book is not ready: {failed}")
    return ids


def rank(parts: list[dict], document_id: int, chunks) -> int | None:
    """Return the position where all parts of the evidence are found, starting at 1."""
    positions = [
        next(
            (
                position
                for position, chunk in enumerate(chunks, 1)
                if chunk.document_id == document_id
                and any(chunk.page_start <= int(page) <= chunk.page_end for page in part)
            ),
            None,
        )
        for part in parts
    ]
    return None if None in positions else max(positions)


async def vector_only(vector: list[float]):
    points = search_index.client.query_points(
        search_index.COLLECTION, query=vector, limit=20, with_payload=False
    ).points
    return await search.load(USER, [point.id for point in points])


async def test_questions(data: dict, ids: dict[str, int]) -> None:
    passed = {"hybrid": 0, "vector only": 0}
    for question in data["questions"]:
        query = question.get("query", question["question"])
        [vector] = await embed(USER, [query])
        found = {
            "hybrid": await search.find(USER, query, 20),
            "vector only": await vector_only(vector),
        }
        ranks = {
            name: rank(question["evidence"], ids[question["book"]], chunks)
            for name, chunks in found.items()
        }
        for name, position in ranks.items():
            passed[name] += position is not None and position <= TOP
        print(f"{question['id']:>2} {ranks}  {query}")
    print(f"\nCorrect page in the top {TOP}, of {len(data['questions'])} questions: {passed}")


async def test_names() -> None:
    """Search for 100 names from the books, such as select_related. The script selects them."""
    async with database.session() as session:
        chunks = (await session.exec(select(Chunk).order_by(Chunk.document_id, Chunk.chunk_index))).all()
    places = defaultdict(set)
    for chunk in chunks:
        for name in re.findall(NAME, chunk.text):
            places[name].add(chunk.id)
    rare = sorted(name for name, found in places.items() if len(found) <= 2)
    names = random.Random(1).sample(rare, 100)
    passed = {"hybrid": 0, "vector only": 0}
    for start in range(0, len(names), MAX_TEXTS):
        batch = names[start : start + MAX_TEXTS]
        for name, vector in zip(batch, await embed(USER, batch)):
            hybrid = search_index.find(vector, name, user_id=USER)[:TOP]
            by_vector = [chunk.id for chunk in (await vector_only(vector))[:TOP]]
            passed["hybrid"] += bool(places[name] & set(hybrid))
            passed["vector only"] += bool(places[name] & set(by_vector))
    print(f"Correct passage in the top {TOP}, of {len(names)} names: {passed}")


async def main() -> None:
    data = json.loads((FOLDER / "questions.json").read_text())
    ids = await add_books(data["books"])
    await test_questions(data, ids)
    await test_names()
    total = (await costs.report(USER))["total"]
    print(f"All runs so far: {total['input_tokens']} tokens, {total['paid_usd']:.4f} US dollars")


if __name__ == "__main__":
    use_own_storage()
    asyncio.run(main())
