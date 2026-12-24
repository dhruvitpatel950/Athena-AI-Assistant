from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

WEB_APP = Path(__file__).parents[2] / "frontend" / "dist"

app = FastAPI(title="Athena")


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


# Keep this last, because "/" matches every path. The folder exists only after a frontend build.
if WEB_APP.is_dir():
    app.mount("/", StaticFiles(directory=WEB_APP, html=True))
