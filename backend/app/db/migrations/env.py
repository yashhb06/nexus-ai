"""Alembic environment. Uses the owner role from ADMIN_DATABASE_URL, not the app role."""

import os

from alembic import context
from app.db.models import Base
from sqlalchemy import create_engine

config = context.config


def database_url() -> str:
    url = config.get_main_option("sqlalchemy.url") or os.environ.get("ADMIN_DATABASE_URL")
    if not url:
        raise RuntimeError("Set ADMIN_DATABASE_URL to run migrations")
    return url


def run_migrations_online() -> None:
    engine = create_engine(database_url())
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=Base.metadata)
        with context.begin_transaction():
            context.run_migrations()
    engine.dispose()


if context.is_offline_mode():
    context.configure(url=database_url(), target_metadata=Base.metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()
else:
    run_migrations_online()
