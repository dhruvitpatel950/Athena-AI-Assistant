import hashlib
from collections.abc import Sequence
from typing import BinaryIO
from uuid import uuid4

from anyio.to_thread import run_sync
from sqlalchemy.exc import IntegrityError
from sqlmodel import select

from app.adapters import database, files
from app.adapters.database import Document
from app.services.conversations import OWNER_ID


class NotFound(Exception):
    pass


class NotAPdf(Exception):
    pass


def _checksum(file: BinaryIO) -> str:
    # The PDF header can start a little later than the first byte.
    if b"%PDF-" not in file.read(1024):
        raise NotAPdf
    file.seek(0)
    return hashlib.file_digest(file, "sha256").hexdigest()


async def _find(checksum: str) -> Document | None:
    async with database.session() as session:
        found = await session.exec(
            select(Document).where(Document.user_id == OWNER_ID, Document.checksum == checksum)
        )
        return found.one_or_none()


async def add(name: str, size: int, file: BinaryIO) -> tuple[Document, bool]:
    """Save a PDF. Return it, and False if the user already had the same file."""
    checksum = await run_sync(_checksum, file)
    if existing := await _find(checksum):
        return existing, False

    document = Document(
        user_id=OWNER_ID,
        original_filename=name.replace("\0", "")[:255],  # PostgreSQL cannot store this character
        storage_key=f"{uuid4()}.pdf",
        checksum=checksum,
        file_size=size,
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
        existing = await _find(checksum)
        if not existing:
            raise
        return existing, False
    return document, True


async def list_all() -> Sequence[Document]:
    """Return the documents, newest first."""
    async with database.session() as session:
        found = await session.exec(
            select(Document).where(Document.user_id == OWNER_ID).order_by(Document.id.desc())
        )
        return found.all()


async def remove(document_id: int) -> None:
    async with database.session() as session:
        found = await session.exec(
            select(Document)
            .where(Document.id == document_id, Document.user_id == OWNER_ID)
            .with_for_update()
        )
        document = found.one_or_none()
        if not document:
            raise NotFound
        # The file first: if this fails, the document stays in the list and the user can try again.
        await run_sync(files.delete, document.storage_key)
        await session.delete(document)
        await session.commit()
