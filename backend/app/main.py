import logging
from pathlib import Path

from fastapi import Depends, FastAPI
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.api import chat, costs
from app.core.security import WebApp, reject_foreign_origin

WEB_FILES = Path(__file__).parents[2] / "frontend" / "dist"

logging.basicConfig(level=logging.INFO, format="%(levelname)s:     %(name)s %(message)s")

app = FastAPI(title="Athena", dependencies=[Depends(reject_foreign_origin)])
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])
app.include_router(chat.router)
app.include_router(costs.router)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


# Keep this last, because "/" matches every path. The folder exists only after a frontend build.
if WEB_FILES.is_dir():
    app.mount("/", WebApp(directory=WEB_FILES, html=True))
