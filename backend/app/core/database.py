"""One SQLAlchemy session boundary for database-backed requests."""

from collections.abc import Iterator
from functools import lru_cache

from fastapi import HTTPException, Request
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session


class Base(DeclarativeBase):
    pass


@lru_cache
def engine_for_url(url: str):
    # Neon may suspend idle computes; pre-ping discards stale pooled connections.
    return create_engine(url, pool_pre_ping=True)


def get_session(request: Request) -> Iterator[Session]:
    url = request.app.state.settings.sqlalchemy_database_url
    if not url:
        raise HTTPException(status_code=503, detail="Database is not configured")
    with Session(engine_for_url(url)) as session:
        yield session
