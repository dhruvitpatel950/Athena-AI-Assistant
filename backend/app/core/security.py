import re
from urllib.parse import urlsplit

from fastapi import HTTPException, Request
from fastapi.staticfiles import StaticFiles

# The browser blocks every request to another website, also if an answer contains a remote image.
CONTENT_SECURITY_POLICY = (
    "default-src 'self'; object-src 'none'; base-uri 'none'; "
    "form-action 'self'; frame-ancestors 'none'"
)


class WebApp(StaticFiles):
    def lookup_path(self, path: str):
        # These are screens of the same web app, not files.
        is_screen = re.fullmatch(r"dashboard|library|chat/\d+", path)
        return super().lookup_path("index.html" if is_screen else path)

    def file_response(self, *args, **kwargs):
        response = super().file_response(*args, **kwargs)
        response.headers["Content-Security-Policy"] = CONTENT_SECURITY_POLICY
        # Ask for a newer version on each visit, or the browser can show an old page after an update.
        response.headers["Cache-Control"] = "no-cache"
        return response


async def reject_foreign_origin(request: Request) -> None:
    """Stop other websites from sending requests to Athena, which has no login."""
    origin = request.headers.get("origin")
    if origin and urlsplit(origin).netloc != request.headers.get("host"):
        raise HTTPException(403, "Requests from other websites are not allowed.")
