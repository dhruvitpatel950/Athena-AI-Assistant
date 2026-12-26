import hashlib
from collections.abc import Sequence
from typing import BinaryIO
from uuid import uuid4

from anyio.to_thread import run_sync
from sqlalchemy.exc import IntegrityError
from sqlmodel import select, update

from app.adapters import database, files, search_index
from app.adapters.database import Document
from app.services.knowledge import ingestion


class NotFound(Exception):
    pass


class NotReady(Exception):
    pass


class NotAPdf(Exception):
    pass


def _checksum(file: BinaryIO) -> str:
    # The PDF header can start a little later than the first byte.
    if b"%PDF-" not in file.read(1024):
        raise NotAPdf
    file.seek(0)
    return hashlib.file_digest(file, "sha256").hexdigest()


async def _find(user_id: int, checksum: str) -> Document | None:
    async with database.session() as session:
        found = await session.exec(
            select(Document).where(Document.user_id == user_id, Document.checksum == checksum)
        )
        return found.one_or_none()


async def add(user_id: int, name: str, size: int, file: BinaryIO) -> tuple[Document, bool]:
    """Save a PDF. Return it, and False if the user already had the same file."""
    checksum = await run_sync(_checksum, file)
    if existing := await _find(user_id, checksum):
        return existing, False

    document = Document(
        user_id=user_id,
        original_filename=name.replace("\0", "")[:255],  # PostgreSQL cannot store this character
        storage_key=f"{uuid4()}.pdf",
        checksum=checksum,
        file_size=size,
        sections=[],
    )
    # shortcut: a failure after this leaves an unused file, clean up when it wastes real space
    await run_sync(files.save, document.storage_key, file)
    try:
        async with database.session() as session:
            session.add(document)
            await session.commit()
    except IntegrityError:
        # Another upload of the same file was faster. Only here is it certain that no row uses this one.
        await run_sync(files.delete, document.storage_key)
        existing = await _find(user_id, checksum)
        if not existing:
            raise
        return existing, False
    ingestion.wake()
    return document, True


async def list_all(user_id: int) -> Sequence[Document]:
    """Return the documents, newest first."""
    async with database.session() as session:
        found = await session.exec(
            select(Document).where(Document.user_id == user_id).order_by(Document.id.desc())
        )
        return found.all()


async def get(user_id: int, document_id: int) -> Document:
    async with database.session() as session:
        found = await session.exec(
            select(Document).where(Document.id == document_id, Document.user_id == user_id)
        )
        if document := found.one_or_none():
            return document
        raise NotFound


async def retry(user_id: int, document_id: int) -> None:
    """Process a failed document again."""
    async with database.session() as session:
        changed = await session.exec(
            update(Document)
            .where(
                Document.id == document_id,
                Document.user_id == user_id,
                Document.status == "failed",
            )
            .values(status="uploaded", attempt_count=0, error_message=None)
        )
        await session.commit()
    if not changed.rowcount:
        raise NotFound
    ingestion.wake()


async def remove(user_id: int, document_id: int) -> None:
    async with database.session() as session:
        found = await session.exec(
            select(Document)
            .where(Document.id == document_id, Document.user_id == user_id)
            .with_for_update()
        )
        document = found.one_or_none()
        if not document:
            raise NotFound
        # The file first: if this fails, the document stays in the list and the user can try again.
        await run_sync(files.delete, document.storage_key)
        await run_sync(search_index.delete, document_id)
        await session.delete(document)
        await session.commit()
