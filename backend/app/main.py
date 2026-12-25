import logging
from pathlib import Path

from fastapi import Depends, FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.adapters.files import FileStorageError
from app.api import chat, conversations, costs, documents
from app.core.security import WebApp, reject_foreign_origin

WEB_FILES = Path(__file__).parents[2] / "frontend" / "dist"

logging.basicConfig(level=logging.INFO, format="%(levelname)s:     %(name)s %(message)s")

logger = logging.getLogger(__name__)

app = FastAPI(title="Athena", dependencies=[Depends(reject_foreign_origin)])
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])
app.include_router(chat.router)
app.include_router(conversations.router)
app.include_router(costs.router)
app.include_router(documents.router)


@app.exception_handler(SQLAlchemyError)
async def database_error(request: Request, error: SQLAlchemyError) -> JSONResponse:
    logger.error("database not available error=%s", type(error).__name__)
    return JSONResponse({"detail": "The database is not available."}, 503)


async def file_storage_error(request: Request, error: Exception) -> JSONResponse:
    logger.error("file storage not available error=%s", type(error).__name__)
    return JSONResponse({"detail": "The file storage is not available."}, 503)


for error_type in FileStorageError:
    app.add_exception_handler(error_type, file_storage_error)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


# Keep this last, because "/" matches every path. The folder exists only after a frontend build.
if WEB_FILES.is_dir():
    app.mount("/", WebApp(directory=WEB_FILES, html=True))
