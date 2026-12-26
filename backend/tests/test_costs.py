from decimal import Decimal

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import insert, select, text
from sqlalchemy.ext.asyncio import create_async_engine

from app.adapters import database, openai_chat
from app.adapters.database import ModelCall
from app.adapters.openai_chat import ModelError, TokenUsage
from app.services.costs import price

HELLO = {"content": "Hello"}


@pytest.mark.parametrize(
    ("model", "usage", "paid", "full_price"),
    [
        # 1M normal input would be long, so these use 100,000 tokens: $0.01 input, $0.05 output.
        ("gpt-6-luna", TokenUsage(100_000, 0, 0, 100_000), "0.06", "0.06"),
        ("gpt-6-luna", TokenUsage(100_000, 100_000, 0, 0), "0.001", "0.01"),
        ("gpt-6-luna", TokenUsage(100_000, 0, 100_000, 0), "0.0125", "0.01"),
        ("gpt-6.1-terra", TokenUsage(100_000, 50_000, 20_000, 10_000), "0.1075", "0.15"),
        ("gpt-6-luna", TokenUsage(272_000, 0, 0, 0), "0.0272", "0.0272"),
        ("gpt-6-luna", TokenUsage(300_000, 100_000, 0, 100_000), "0.117", "0.135"),
        # Together AI has no extra price for long input.
        ("zai-org/GLM-5.3-Flash", TokenUsage(300_000, 100_000, 0, 100_000), "0.083", "0.095"),
    ],
)
def test_price(model, usage, paid, full_price):
    assert price(model, usage) == (Decimal(paid), Decimal(full_price))


def test_unknown_model_has_no_price():
    assert price("new-model", TokenUsage(1, 0, 0, 1)) == (None, None)


def chat(client, monkeypatch, *parts, error=None):
    async def stream_reply(instructions, messages, **options):
        for part in parts:
            yield part
        if error:
            raise error

    monkeypatch.setattr(openai_chat, "stream_reply", stream_reply)
    return client.post("/api/v1/chat", json=HELLO).text


def test_saves_the_cost_of_an_answer(client, monkeypatch, db):
    answer = chat(client, monkeypatch, "Hi", TokenUsage(2000, 1500, 0, 100))

    assert "input_tokens" not in answer
    assert client.get("/api/v1/costs").json()["total"] == {
        "calls": 1,
        "unknown_calls": 0,
        "input_tokens": 2000,
        "cached_tokens": 1500,
        "output_tokens": 100,
        "paid_usd": 0.000115,
        "full_price_usd": 0.00025,
    }


def test_failed_answer_with_usage_still_costs_money(client, monkeypatch, db):
    error = ModelError("incomplete", "Stopped.", True)
    chat(client, monkeypatch, "Hi", TokenUsage(1000, 0, 0, 0), error=error)

    assert client.get("/api/v1/costs").json()["total"]["paid_usd"] == 0.0001


@pytest.mark.parametrize(("code", "calls"), [("timeout", 1), ("rate_limit", 0), ("no_key", 0)])
def test_unknown_cost_is_counted_only_if_openai_can_charge(client, monkeypatch, db, code, calls):
    chat(client, monkeypatch, error=ModelError(code, "Failed.", True))

    total = client.get("/api/v1/costs").json()["total"]
    assert (total["calls"], total["unknown_calls"], total["paid_usd"]) == (calls, calls, 0)


def test_groups_by_utc_day_newest_first(client, db):
    for created_at in ("2026-12-24T23:59Z", "2026-12-25T00:01Z", "2026-12-25T05:00+05:30"):
        db.execute(insert(ModelCall).values(
            user_id=1, model="m", created_at=text(f"'{created_at}'"), paid_usd=1, full_price_usd=2
        ))

    days = client.get("/api/v1/costs").json()["days"]

    assert [(d["day"], d["calls"], d["paid_usd"]) for d in days] == [
        ("2026-12-25", 1, 1),
        ("2026-12-24", 2, 2),
    ]


def test_does_not_ask_openai_when_the_cost_cannot_be_saved(client, monkeypatch, db):
    broken = database.engine.url.set(port=1)
    monkeypatch.setattr(database, "engine", create_async_engine(broken))

    answer = chat(client, monkeypatch, "Hi")

    assert "no_database" in answer and "event: token" not in answer
    assert client.get("/api/v1/costs").status_code == 503
    assert db.scalar(select(ModelCall.id)) is None


def test_migrations_match_the_tables():
    command.check(Config(toml_file="pyproject.toml"))
