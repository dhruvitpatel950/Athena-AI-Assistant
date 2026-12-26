import asyncio
import sys

import pytest
from sqlalchemy import select, update

from app.adapters import files
from app.adapters.database import Chunk, Document, Section
from app.main import app
from app.services import documents
from app.services.knowledge import extract, ingestion
from test_documents import DOCUMENTS, empty_library, stored, upload  # noqa: F401


def make_pdf(pages, outline=()):
    """Build a PDF. A page is a list of (size, text). The outline is a list of (title, page)."""
    first_page, first_mark = 4, 4 + 2 * len(pages)
    objects = [
        f"<</Type/Catalog/Pages 2 0 R{f'/Outlines {first_mark} 0 R' if outline else ''}>>",
        f"<</Type/Pages/Count {len(pages)}/Kids[{' '.join(f'{first_page + 2 * i} 0 R' for i in range(len(pages)))}]>>",
        "<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>",
    ]
    for i, lines in enumerate(pages):
        content = "BT 50 750 Td " + " ".join(f"/F {size} Tf ({text}) Tj 0 -30 Td" for size, text in lines) + " ET"
        objects += [
            f"<</Type/Page/Parent 2 0 R/MediaBox[0 0 600 800]/Resources<</Font<</F 3 0 R>>>>/Contents {first_page + 2 * i + 1} 0 R>>",
            f"<</Length {len(content)}>>stream\n{content}\nendstream",
        ]
    if outline:
        last = first_mark + len(outline)
        objects.append(f"<</Type/Outlines/First {first_mark + 1} 0 R/Last {last} 0 R/Count {len(outline)}>>")
        for i, (title, page) in enumerate(outline, first_mark + 1):
            following = f"/Next {i + 1} 0 R" if i < last else ""
            objects.append(
                f"<</Title({title})/Parent {first_mark} 0 R{following}/Dest[{first_page + 2 * (page - 1)} 0 R/Fit]>>"
            )
    body, offsets = b"%PDF-1.7\n", []
    for number, item in enumerate(objects, 1):
        offsets.append(len(body))
        body += f"{number} 0 obj{item}endobj\n".encode()
    table = "".join(f"{offset:010} 00000 n \n" for offset in offsets)
    size = len(objects) + 1
    return body + (
        f"xref\n0 {size}\n0000000000 65535 f \n{table}trailer<</Size {size}/Root 1 0 R>>\nstartxref\n{len(body)}\n%%EOF"
    ).encode()


TEXT = [(10, "This is normal text in a book.")] * 3
BOOK = make_pdf([TEXT, [(20, "Loops"), *TEXT], TEXT, [(20, "Lists"), *TEXT]], [("Loops", 2), ("Lists", 4)])


def process(client, content):
    upload(client, content)
    while asyncio.run(ingestion.process_next()):
        pass
    return client.get(DOCUMENTS).json()[0]


def test_reads_a_book_into_chapters_and_chunks(client, db):
    assert upload(client, BOOK).json()["status"] == "uploaded"
    document = process(client, BOOK)

    assert (document["status"], document["error_message"]) == ("ready", None)
    assert (document["page_count"], document["structure_source"]) == (4, "outline")
    assert document["sections"] == [
        {"title": "Loops", "page_start": 2, "page_end": 3},
        {"title": "Lists", "page_start": 4, "page_end": 4},
    ]
    chunks = db.execute(
        select(Chunk.chunk_index, Chunk.page_start, Chunk.page_end, Section.title)
        .join(Section, isouter=True)
        .order_by(Chunk.chunk_index)
    ).all()
    assert chunks == [(0, 1, 1, None), (1, 2, 3, "Loops"), (2, 4, 4, "Lists")]
    assert db.scalar(select(Chunk.text).where(Chunk.chunk_index == 2)).startswith("Lists\nThis is")

    client.delete(f"{DOCUMENTS}/{document['id']}")
    assert db.execute(select(Section.id).union(select(Chunk.id))).all() == []


def test_finds_chapters_by_large_text(client):
    document = process(client, make_pdf([[(20, "Loops"), *TEXT], TEXT, [(20, "Lists and"), (20, "tuples"), *TEXT]]))

    assert document["structure_source"] == "headings"
    assert [(s["title"], s["page_start"]) for s in document["sections"]] == [("Loops", 1), ("Lists and tuples", 3)]


def test_book_without_chapters_is_ready(client):
    document = process(client, make_pdf([TEXT, TEXT]))

    assert (document["status"], document["structure_source"], document["sections"]) == ("ready", None, [])


@pytest.mark.parametrize(
    "content, reason",
    [
        (b"%PDF-1.7 Hello", "damaged"),
        (make_pdf([[], [], TEXT]), "scanned"),
        (make_pdf([[]]), "scanned"),
    ],
)
def test_explains_why_a_pdf_failed(client, content, reason):
    document = process(client, content)

    assert document["status"] == "failed"
    assert reason in document["error_message"]


class Bookmark:
    def __init__(self, level, title, page):
        self.level, self.title, self.page = level, title, page

    def get_title(self):
        return self.title

    def get_dest(self):
        return self

    def get_index(self):
        return self.page - 1


@pytest.mark.parametrize(
    "marks",
    [
        [(0, "One", 1), (1, "Detail", 2), (0, "Two", 3)],
        [(0, "The Book", 1), (1, "One", 1), (2, "Detail", 2), (1, "Two", 3)],
    ],
)
def test_outline_gives_chapters_without_their_parts(marks):
    class Pdf:
        def get_toc(self):
            return [Bookmark(*mark) for mark in marks]

    assert extract._outline(Pdf()) == [("One", 1), ("Two", 3)]


def test_outline_with_parts_gives_the_chapters_inside():
    marks = [(0, "Preface", 1), (0, "Part I", 2), (1, "One", 3), (2, "Detail", 4), (0, "Index", 9), (1, "A", 9)]

    class Pdf:
        def get_toc(self):
            return [Bookmark(*mark) for mark in marks]

    assert extract._outline(Pdf()) == [("Preface", 1), ("Part I", 2), ("One", 3), ("Index", 9)]


def test_chunks_overlap_and_keep_pages_and_chapters():
    pages = ["\n".join(f"page {n} line {i} " + "x" * 80 for i in range(40)) for n in range(1, 4)]
    chunks = extract.chunk(pages, [3])

    assert all(len(chunk["text"]) <= extract.CHUNK_CHARS for chunk in chunks)
    assert {(chunk["section"], chunk["page_end"] == 3) for chunk in chunks} == {(None, False), (0, True)}
    first, second = chunks[0]["text"].splitlines(), chunks[1]["text"].splitlines()
    assert 0 < len("\n".join(set(first) & set(second))) <= extract.OVERLAP_CHARS
    assert {line for chunk in chunks for line in chunk["text"].splitlines()} == set("\n".join(pages).splitlines())
    for chunk in chunks:
        assert f"page {chunk['page_start']} " in chunk["text"].splitlines()[0]
        assert f"page {chunk['page_end']} " in chunk["text"].splitlines()[-1]


def test_very_long_line_is_split():
    chunks = extract.chunk(["x" * 6000], [])

    assert [len(chunk["text"]) for chunk in chunks] == [2600, 2600, 800]


def test_text_is_safe_to_store():
    assert extract._clean("con\ufffe\r\ntrol\0 \ud800a\r\nb") == "control a\nb"


@pytest.mark.parametrize(
    "code, limit, reason",
    [("import os; os.abort()", 60, "could not read"), ("import time; time.sleep(60)", 1, "too long")],
)
def test_crash_or_endless_extraction_only_fails_the_document(client, monkeypatch, code, limit, reason):
    real = asyncio.create_subprocess_exec
    monkeypatch.setattr(ingestion, "TIME_LIMIT_SECONDS", limit)
    monkeypatch.setattr(
        asyncio, "create_subprocess_exec", lambda *_, **options: real(sys.executable, "-c", code, **options)
    )
    document = process(client, BOOK)
    assert (document["status"], reason in document["error_message"]) == ("failed", True)
    assert client.get("/health").status_code == 200

    monkeypatch.undo()
    monkeypatch.setattr(files, "BUCKET", "athena-test")
    path = f"{DOCUMENTS}/{document['id']}/retry"
    assert (client.post(path).status_code, client.post(path).status_code) == (204, 404)
    assert process(client, BOOK)["status"] == "ready"


def test_stops_after_three_attempts(client, db):
    upload(client, BOOK)
    db.execute(update(Document).values(status="processing", attempt_count=2))
    assert process(client, BOOK)["status"] == "ready"
    db.execute(update(Document).values(status="processing"))  # this was attempt 3
    assert process(client, BOOK)["status"] == "failed"


def test_can_process_the_same_document_again(client, db):
    process(client, BOOK)
    db.execute(update(Document).values(status="uploaded", attempt_count=0))
    assert process(client, BOOK)["status"] == "ready"
    assert len(db.execute(select(Chunk.id)).all()) == 3


def test_document_deleted_during_the_work_stays_deleted(client, db, monkeypatch):
    document_id = upload(client, BOOK).json()["id"]
    real = ingestion._extract

    async def delete_first(path):
        await documents.remove(1, document_id)
        return await real(path)

    monkeypatch.setattr(ingestion, "_extract", delete_first)
    assert asyncio.run(ingestion.process_next())
    assert client.get(DOCUMENTS).json() == []
    assert db.execute(select(Chunk.id)).all() == []


def test_missing_file_fails_the_document(client):
    upload(client, BOOK)
    for item in files.client.list_objects_v2(Bucket="athena-test")["Contents"]:
        files.delete(item["Key"])
    assert "missing" in process(client, BOOK)["error_message"]


def test_worker_starts_with_the_app_and_survives_an_error(client, monkeypatch):
    real, calls = ingestion.process_next, []

    async def fail_once():
        calls.append(1)
        if len(calls) == 1:
            raise OSError
        return await real()

    monkeypatch.setattr(ingestion, "process_next", fail_once)
    monkeypatch.setattr(ingestion, "RETRY_SECONDS", 0)
    with client:
        upload(client, BOOK)
        for _ in range(200):
            if client.get(DOCUMENTS).json()[0]["status"] == "ready":
                break
            client.portal.call(asyncio.sleep, 0.05)
        assert client.get(DOCUMENTS).json()[0]["status"] == "ready"
    assert stored() == [BOOK]
