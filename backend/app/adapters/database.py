from sqlalchemy import (
    URL,
    BigInteger,
    Column,
    DateTime,
    Identity,
    Integer,
    MetaData,
    Numeric,
    Table,
    Text,
    func,
)
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import settings

metadata = MetaData()

# One row for each request to a paid model. Empty tokens mean that OpenAI did not report them.
model_calls = Table(
    "model_calls",
    metadata,
    Column("id", BigInteger, Identity(), primary_key=True),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
    Column("model", Text, nullable=False),
    Column("input_tokens", Integer),
    Column("cached_tokens", Integer),
    Column("cache_write_tokens", Integer),
    Column("output_tokens", Integer),
    # Saved with the call, so a later price change does not change old costs.
    Column("paid_usd", Numeric),
    Column("full_price_usd", Numeric),
)

# shortcut: a new connection for each use, add a pool when Athena has more than one user
engine = create_async_engine(
    URL.create(
        "postgresql+psycopg",
        username="athena",
        password=settings.postgres_password.get_secret_value(),
        host=settings.postgres_host,
        port=settings.postgres_port,
        database="athena",
    ),
    poolclass=NullPool,
    connect_args={"connect_timeout": 5},
)
