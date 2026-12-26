from datetime import datetime

from fastapi import APIRouter, HTTPException, Response, UploadFile
from pydantic import BaseModel

from app.api.auth import CurrentUser
from app.services import documents

# The web page allows 100 MB. The rest is for the other parts of the request.
MAX_UPLOAD_BYTES = 101 * 1024 * 1024

router = APIRouter(prefix="/api/v1/documents")


class Section(BaseModel):
    title: str
    page_start: int
    page_end: int


class Document(BaseModel):
    id: int
    original_filename: str
    file_size: int
    created_at: datetime
    status: str
    error_message: str | None
    page_count: int | None
    structure_source: str | None
    sections: list[Section]


@router.post("", status_code=201, max_body_size=MAX_UPLOAD_BYTES)
async def upload_document(
    file: UploadFile, response: Response, user: CurrentUser
) -> Document:
    """Save a PDF. The status is 200 if the same file is already in the library."""
    try:
        document, is_new = await documents.add(user.id, file.filename, file.size, file.file)
    except documents.NotAPdf:
        raise HTTPException(415, "This file is not a PDF.") from None
    if not is_new:
        response.status_code = 200
    return document


@router.get("")
async def list_documents(user: CurrentUser) -> list[Document]:
    return await documents.list_all(user.id)


@router.post("/{document_id}/retry", status_code=204)
async def retry_document(document_id: int, user: CurrentUser) -> None:
    try:
        await documents.retry(user.id, document_id)
    except documents.NotFound:
        raise HTTPException(404, "There is no failed document with this ID.") from None


@router.delete("/{document_id}", status_code=204)
async def delete_document(document_id: int, user: CurrentUser) -> None:
    try:
        await documents.remove(user.id, document_id)
    except documents.NotFound:
        raise HTTPException(404, "This document does not exist.") from None
