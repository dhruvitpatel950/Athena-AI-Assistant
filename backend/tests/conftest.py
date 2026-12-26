import re
import zlib

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

from app.adapters import database, files, openai_embeddings, search_index
from app.adapters.database import User
from app.adapters.openai_chat import TokenUsage
from app.api.auth import current_user
from app.core.config import settings
from app.main import app


async def fake_embed(texts):
    """Texts with the same words get similar vectors."""
    vectors = [[0.001] * openai_embeddings.DIMENSIONS for _ in texts]
    for text_, vector in zip(texts, vectors):
        for word in re.findall(r"\w+", text_.lower()):
            vector[zlib.crc32(word.encode()) % len(vector)] += 1
    return vectors, TokenUsage(1000 * len(texts), 0, 0, 0)


@pytest.fixture(autouse=True)
def no_real_key(monkeypatch):
    """Tests must never use the real keys, model, or files in .env."""
    monkeypatch.setattr(files, "BUCKET", "athena-test")
    monkeypatch.setattr(search_index, "COLLECTION", "athena-test")
    monkeypatch.setattr(openai_embeddings, "embed", fake_embed)
    monkeypatch.setattr(settings, "chat_model", "gpt-6-luna")
    monkeypatch.setattr(settings, "openai_api_key", SecretStr(""))
    monkeypatch.setattr(settings, "together_api_key", SecretStr(""))


@pytest.fixture(scope="session", autouse=True)
def test_database():
    """Create an empty database, so tests never touch the real costs."""
    server = create_engine(database.engine.url, isolation_level="AUTOCOMMIT")
    with server.connect() as connection:
        connection.execute(text("DROP DATABASE IF EXISTS athena_test WITH (FORCE)"))
        connection.execute(text("CREATE DATABASE athena_test"))
    url = database.engine.url.set(database="athena_test")
    database.engine = create_async_engine(url, poolclass=NullPool)
    command.upgrade(Config(toml_file="pyproject.toml"), "head")
    return create_engine(url, poolclass=NullPool)


@pytest.fixture
def db(test_database):
    """Return a connection to the empty test database."""
    with test_database.connect().execution_options(isolation_level="AUTOCOMMIT") as connection:
        connection.execute(text("TRUNCATE model_calls, login_sessions, conversations, messages, documents, sections, chunks"))
        connection.execute(text("DELETE FROM users WHERE id <> 1"))
        connection.execute(text("UPDATE users SET display_name = 'Owner', email = NULL, password_hash = NULL"))
        yield connection


@pytest.fixture
def client():
    """The browser of the built-in user, already logged in."""
    app.dependency_overrides[current_user] = lambda: User(id=1, display_name="Asha")
    yield TestClient(app, base_url="http://localhost:8000")
    app.dependency_overrides.clear()
