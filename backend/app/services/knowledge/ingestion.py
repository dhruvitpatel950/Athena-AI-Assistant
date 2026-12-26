import asyncio
import json
import logging
import sys
from tempfile import NamedTemporaryFile

from anyio.to_thread import run_sync
from sqlmodel import col, delete, select

from app.adapters import database, files
from app.adapters.database import Chunk, Document, Section

logger = logging.getLogger(__name__)

TIME_LIMIT_SECONDS = 600
MAX_ATTEMPTS = 3
RETRY_SECONDS = 30
UNREADABLE = "Athena could not read this PDF."

_new_work = asyncio.Event()


def wake() -> None:
    """Tell the worker that a document is waiting."""
    _new_work.set()


async def run() -> None:
    """Process the waiting documents one by one, until Athena stops."""
    global _new_work
    _new_work = asyncio.Event()
    while True:
        _new_work.clear()
        try:
            while await process_next():
                pass
        except Exception as error:  # the worker must survive everything, such as a storage outage
            # Only the type, because the text can contain a part of the document.
            logger.error("ingestion stopped error=%s", type(error).__name__)
            await asyncio.sleep(RETRY_SECONDS)
            continue
        await _new_work.wait()


async def process_next() -> bool:
    """Process the oldest waiting document. Return False if there is none."""
    async with database.session() as session:
        found = await session.exec(
            select(Document)
            # Only one worker exists, so "processing" means that Athena stopped before the end.
            .where(col(Document.status).in_(["uploaded", "processing"]))
            .order_by(col(Document.id))
            .limit(1)
        )
        document = found.one_or_none()
    if not document:
        return False
    if document.attempt_count >= MAX_ATTEMPTS:
        await _finish(document.id, {"error": UNREADABLE})
        return True

    with NamedTemporaryFile(suffix=".pdf") as file:
        if not await run_sync(files.load, document.storage_key, file):
            await _finish(document.id, {"error": "The PDF file is missing. Delete it, then upload it again."})
            return True
        # Count the attempt before the work, so one bad PDF cannot stop Athena at every start.
        async with database.session() as session:
            if not (current := await session.get(Document, document.id, with_for_update=True)):
                return True  # deleted a moment ago
            current.status = "processing"
            current.attempt_count += 1
            await session.commit()
        await _finish(document.id, await _extract(file.name))
    return True


async def _extract(path: str) -> dict:
    process = await asyncio.create_subprocess_exec(
        sys.executable, "-m", "app.services.knowledge.extract", path,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.DEVNULL,
        env={},  # a PDF that takes over this process finds no keys here
    )
    try:
        async with asyncio.timeout(TIME_LIMIT_SECONDS):
            output, _ = await process.communicate()
    except TimeoutError:
        return {"error": "This PDF took too long to read."}
    finally:
        if process.returncode is None:
            process.kill()
            await process.wait()
    if process.returncode != 0:
        logger.warning("extraction crashed code=%d", process.returncode)
        return {"error": UNREADABLE}
    return json.loads(output)


async def _finish(document_id: int, result: dict) -> None:
    async with database.session() as session:
        document = await session.get(Document, document_id, with_for_update=True)
        if not document:
            return  # deleted during the work
        document.error_message = result.get("error")
        document.status = "failed" if document.error_message else "ready"
        if document.status == "ready":
            document.page_count = result["page_count"]
            document.structure_source = result["structure_source"]
            for table in (Chunk, Section):
                await session.exec(delete(table).where(table.document_id == document_id))
            sections = [Section(document_id=document_id, **section) for section in result["sections"]]
            session.add_all(sections)
            await session.flush()  # to get the section IDs
            for index, chunk in enumerate(result["chunks"]):
                section = chunk.pop("section")
                section_id = None if section is None else sections[section].id
                session.add(
                    Chunk(document_id=document_id, section_id=section_id, chunk_index=index, **chunk)
                )
        await session.commit()
    logger.info("ingestion document=%d status=%s", document_id, document.status)
