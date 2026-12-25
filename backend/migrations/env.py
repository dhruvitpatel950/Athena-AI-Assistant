from alembic import context
from sqlalchemy import create_engine
from sqlmodel import SQLModel

from app.adapters import database

with create_engine(database.engine.url).connect() as connection:
    context.configure(connection=connection, target_metadata=SQLModel.metadata)
    with context.begin_transaction():
        context.run_migrations()
