import asyncio
import io
from contextlib import suppress

import pytest
from sqlalchemy import insert, select, update

from app.adapters import files, search_index
from app.adapters.database import Document, User
from app.api import documents as api
from app.services import documents

DOCUMENTS = "/api/v1/documents"
PDF = b"%PDF-1.7 Hello"


@pytest.fixture(autouse=True)
def empty_library(db):
    yield
    with suppress(files.client.exceptions.NoSuchBucket):  # before the first upload
        for item in files.client.list_objects_v2(Bucket="athena-test").get("Contents", []):
            files.delete(item["Key"])
    search_index.client.delete_collection("athena-test")


def upload(client, content=PDF, name="book.pdf"):
    return client.post(DOCUMENTS, files={"file": (name, content)})


def stored():
    """Return the content of all files in the storage."""
    objects = files.client.list_objects_v2(Bucket="athena-test").get("Contents", [])
    return [
        files.client.get_object(Bucket="athena-test", Key=item["Key"])["Body"].read()
        for item in objects
    ]


def test_uploads_lists_and_deletes_a_pdf(client):
    response = upload(client, name="../../मेरी book.pdf")
    document = response.json()

    assert response.status_code == 201
    assert set(document) == {
        "id", "original_filename", "file_size", "created_at", "status",
        "error_message", "page_count", "structure_source", "sections",
    }
    assert (document["original_filename"], document["file_size"]) == ("../../मेरी book.pdf", 14)
    assert client.get(DOCUMENTS).json() == [document]
    assert stored() == [PDF]

    assert client.delete(f"{DOCUMENTS}/{document['id']}").status_code == 204
    assert client.delete(f"{DOCUMENTS}/{document['id']}").status_code == 404
    assert client.get(DOCUMENTS).json() == []
    assert stored() == []


def test_large_pdf_is_saved_completely(client):
    content = PDF + bytes(range(256)) * 20_000  # 5 MB, so it goes through a temporary file

    assert upload(client, content).status_code == 201
    assert stored() == [content]


def test_same_file_is_saved_once(client):
    first = upload(client)
    again = upload(client, name="other name.pdf")

    assert (again.status_code, again.json()) == (200, first.json())
    assert len(stored()) == 1


def test_same_file_twice_at_the_same_time_is_saved_once(client):
    async def both():
        return await asyncio.gather(
            *(documents.add(1, "a.pdf", len(PDF), io.BytesIO(PDF)) for _ in range(2))
        )

    (first, first_new), (second, second_new) = asyncio.run(both())

    assert first.id == second.id
    assert sorted([first_new, second_new]) == [False, True]
    assert stored() == [PDF]


@pytest.mark.parametrize("content", [b"", b"Hello", b"x" * 2000 + PDF])
def test_rejects_a_file_that_is_not_a_pdf(client, content):
    assert upload(client, content).status_code == 415
    assert client.get(DOCUMENTS).json() == []


def test_rejects_a_file_that_is_too_large(client):
    assert upload(client, PDF + bytes(api.MAX_UPLOAD_BYTES)).status_code == 413
    assert stored() == []


def test_cannot_use_a_document_of_another_user(client, db):
    document_id = upload(client).json()["id"]
    other = db.scalar(insert(User).values(display_name="Other").returning(User.id))
    db.execute(update(Document).values(user_id=other))

    assert client.get(DOCUMENTS).json() == []
    assert client.delete(f"{DOCUMENTS}/{document_id}").status_code == 404
    assert stored() == [PDF]
    assert upload(client).status_code == 201  # the other user's copy stays secret


def test_document_stays_when_the_storage_is_down(client, db, monkeypatch):
    document_id = upload(client).json()["id"]
    broken = files.boto3.client(
        "s3", endpoint_url="http://localhost:1", region_name="us-east-1",
        aws_access_key_id="a", aws_secret_access_key="b",
        config=files.Config(retries={"max_attempts": 0}),
    )
    with monkeypatch.context() as patch:
        patch.setattr(files, "client", broken)
        assert client.delete(f"{DOCUMENTS}/{document_id}").status_code == 503
        assert upload(client, PDF + b"2").status_code == 503

    assert db.scalars(select(Document.id)).all() == [document_id]
    assert client.delete(f"{DOCUMENTS}/{document_id}").status_code == 204
