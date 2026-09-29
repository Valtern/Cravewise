"""Alembic environment using the same DATABASE_URL as the API."""

from sqlalchemy import create_engine
from sqlalchemy.pool import NullPool

import app.models  # noqa: F401 - registers tables on Base.metadata
from alembic import context
from app.core.config import get_settings
from app.core.database import Base

target_metadata = Base.metadata


def database_url() -> str:
    url = get_settings().sqlalchemy_database_url
    if not url:
        raise RuntimeError("DATABASE_URL is required to run migrations")
    return url


def run_migrations_offline() -> None:
    context.configure(url=database_url(), target_metadata=target_metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    engine = create_engine(database_url(), poolclass=NullPool)
    try:
        with engine.connect() as connection:
            context.configure(connection=connection, target_metadata=target_metadata)
            with context.begin_transaction():
                context.run_migrations()
    finally:
        engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
