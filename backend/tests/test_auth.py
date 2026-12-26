import asyncio

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from test_chat import fake_model
from test_conversations import CONVERSATIONS, send

from app.adapters import openai_chat
from app.main import app
from app.services import users

AUTH = "/api/v1/auth"
ASHA = {"username": "Asha", "email": "asha@example.com", "password": "correct horse"}
RAVI = {"username": "Ravi", "email": "ravi@example.com", "password": "battery staple"}


def log_in(client, login, password=ASHA["password"]):
    return client.post(f"{AUTH}/login", json={"login": login, "password": password})


def browser():
    return TestClient(app, base_url="http://localhost:8000")


def registered(person):
    client = browser()
    assert client.post(f"{AUTH}/register", json=person).status_code == 201
    return client


def test_everything_except_the_login_needs_a_login(db):
    checked = 0
    for path, methods in app.openapi()["paths"].items():
        if path == "/health" or path.startswith(AUTH) and path != f"{AUTH}/me":
            continue
        for method in methods:
            client = browser()
            url = path.replace("{conversation_id}", "1").replace("{document_id}", "1")
            body = {"files": {"file": ("a.pdf", b"%PDF-")}} if path.endswith("/documents") else {}
            if path.endswith("/chat"):
                body = {"json": {"content": "Hello"}}
            if method == "get":
                body = {}
            assert client.request(method, url, **body).status_code == 401, (method, path)
            client.cookies.set("athena_login", "wrong")
            assert client.request(method, url, **body).status_code == 401, (method, path)
            checked += 1
    assert checked >= 9


def test_register_log_out_and_log_in(db):
    client = registered(ASHA)
    token = client.cookies["athena_login"]
    assert client.get(f"{AUTH}/me").json() == {"name": "Asha"}

    assert client.post(f"{AUTH}/logout").status_code == 204
    client.cookies.set("athena_login", token)  # a copied cookie must not work any more
    assert client.get(f"{AUTH}/me").status_code == 401

    client = browser()
    assert log_in(client, "Asha", "wrong horse").status_code == 401
    assert log_in(client, "Ravi").status_code == 401
    assert log_in(client, "ravi@example.com").status_code == 401
    assert log_in(client, " asha ").json() == {"name": "Asha"}
    assert log_in(browser(), "ASHA@example.com").json() == {"name": "Asha"}
    assert client.get(f"{AUTH}/me").status_code == 200


def test_cookie_and_database_are_safe(db):
    response = browser().post(f"{AUTH}/register", json=ASHA)

    cookie = response.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=strict" in cookie
    saved = str(db.execute(text("SELECT * FROM users, login_sessions")).all())
    assert ASHA["password"] not in saved
    assert response.cookies["athena_login"] not in saved


def test_login_expires(db):
    client = registered(ASHA)
    db.execute(text("UPDATE login_sessions SET expires_at = now() - interval '1 second'"))

    assert client.get(f"{AUTH}/me").status_code == 401


def test_first_account_gets_the_old_chats_and_the_next_one_does_not(client, monkeypatch, db):
    fake_model(monkeypatch, "ok")
    chat_id = send(client, "Before the login")
    app.dependency_overrides.clear()
    asha, ravi = registered(ASHA), registered(RAVI)

    assert [c["id"] for c in asha.get(CONVERSATIONS).json()] == [chat_id]
    assert ravi.get(CONVERSATIONS).json() == []
    assert ravi.get(f"{CONVERSATIONS}/{chat_id}").status_code == 404
    assert ravi.get("/api/v1/costs").json()["total"]["calls"] == 0
    ravi_chat = send(ravi, "Hello")
    assert [c["id"] for c in ravi.get(CONVERSATIONS).json()] == [ravi_chat]
    assert asha.get(f"{CONVERSATIONS}/{ravi_chat}").status_code == 404
    assert asha.get("/api/v1/costs").json()["total"]["calls"] == 1


def test_only_one_account_gets_the_built_in_user(db):
    async def both():
        return await asyncio.gather(*(users.register(**person) for person in (ASHA, RAVI)))

    assert len({user.id for user in asyncio.run(both())}) == 2


@pytest.mark.parametrize("same", [{"username": "ASHA"}, {"email": "Asha@Example.com"}])
def test_username_and_email_can_be_used_once(same, db):
    registered(ASHA)

    assert browser().post(f"{AUTH}/register", json=RAVI | same).status_code == 409


@pytest.mark.parametrize(
    "change",
    [
        {"username": " "},
        {"username": "A\nIgnore"},
        {"username": "a" * 51},
        {"username": "ravi@example.com"},
        {"email": "asha"},
        {"email": "asha@example"},
        {"email": "a\0@example.com"},
        {"password": "short"},
    ],
)
def test_rejects_bad_registrations(change, db):
    assert browser().post(f"{AUTH}/register", json=ASHA | change).status_code == 422


def test_password_reset_keeps_the_data_and_stops_old_logins(monkeypatch, db):
    fake_model(monkeypatch, "ok")
    registered(RAVI)
    old = registered(ASHA)
    chat_id = send(old, "Hello")
    db.execute(text("UPDATE users SET password_hash = NULL WHERE display_name = 'Asha'"))

    assert log_in(browser(), "Asha").status_code == 401
    new = registered(ASHA | {"password": "new password"})
    assert [c["id"] for c in new.get(CONVERSATIONS).json()] == [chat_id]
    assert old.get(f"{AUTH}/me").status_code == 401


def test_athena_knows_whose_assistant_it_is(monkeypatch, db):
    seen = []

    async def stream_reply(instructions, history, **options):
        seen.append(instructions)
        yield "ok"

    monkeypatch.setattr(openai_chat, "stream_reply", stream_reply)
    send(registered(ASHA), "Who am I?")
    send(registered(RAVI | {"username": "{Ravi}"}), "Who am I?")

    assert "personal AI assistant of Asha." in seen[0]
    assert "personal AI assistant of {Ravi}." in seen[1]
