import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

from app.adapters import database, files
from app.core.config import settings
from app.main import app


@pytest.fixture(autouse=True)
def no_real_key(monkeypatch):
    """Tests must never use the real keys, model, or files in .env."""
    monkeypatch.setattr(files, "BUCKET", "athena-test")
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
        connection.execute(text("TRUNCATE model_calls, conversations, messages, documents, sections, chunks"))
        yield connection


@pytest.fixture
def client():
    return TestClient(app, base_url="http://localhost:8000")
