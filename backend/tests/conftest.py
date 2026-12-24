import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.core.config import settings
from app.main import app


@pytest.fixture(autouse=True)
def no_real_key(monkeypatch):
    """Tests must never use the real key in .env."""
    monkeypatch.setattr(settings, "openai_api_key", SecretStr(""))


@pytest.fixture
def client():
    return TestClient(app, base_url="http://localhost:8000")
