from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.security import WebApp


def test_web_page_blocks_other_websites(tmp_path):
    (tmp_path / "index.html").write_text("Athena")
    app = FastAPI()
    app.mount("/", WebApp(directory=tmp_path, html=True))

    response = TestClient(app).get("/")

    assert response.text == "Athena"
    assert "default-src 'self'" in response.headers["content-security-policy"]


def test_browser_checks_for_a_new_version(tmp_path):
    (tmp_path / "index.html").write_text("Old")
    app = FastAPI()
    app.mount("/", WebApp(directory=tmp_path, html=True))
    client = TestClient(app)
    first = client.get("/")
    saved = {"If-None-Match": first.headers["etag"]}

    assert first.headers["cache-control"] == "no-cache"
    assert client.get("/", headers=saved).status_code == 304

    (tmp_path / "index.html").write_text("New page")
    assert client.get("/", headers=saved).text == "New page"


def test_screen_addresses_open_the_web_app(tmp_path):
    (tmp_path / "index.html").write_text("Athena")
    app = FastAPI()
    app.mount("/", WebApp(directory=tmp_path, html=True))
    client = TestClient(app)

    for path in ("/dashboard", "/dashboard/", "/library", "/chat/12"):
        assert client.get(path).text == "Athena"
    for path in ("/other", "/chat/x", "/chat/12/x"):
        assert client.get(path).status_code == 404
