"""One SQLAlchemy session boundary for database-backed requests."""

from collections.abc import Iterator
from functools import lru_cache

from fastapi import HTTPException, Request
from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import DeclarativeBase, Session


class Base(DeclarativeBase):
    pass


@lru_cache
def engine_for_url(url: str):
    # Neon may suspend idle computes; pre-ping discards stale pooled connections.
    return create_engine(url, pool_pre_ping=True)


@lru_cache
def api_engine_for_url(url: str):
    """Bound API connections separately from offline import/sync tooling."""
    if make_url(url).get_backend_name() != "postgresql":
        return engine_for_url(url)
    return create_engine(
        url,
        pool_pre_ping=True,
        pool_size=4,
        max_overflow=0,
        pool_timeout=2,
        connect_args={"connect_timeout": 5},
    )


@event.listens_for(Session, "after_begin")
def api_transaction_limits(session, transaction, connection):
    # SET LOCAL works with transaction poolers and is reapplied after auth commits.
    # This marker is set only by the HTTP dependency; ingestion is unaffected.
    if session.info.get("api_request") and connection.dialect.name == "postgresql":
        # One network round trip, with the same transaction-local protections.
        connection.execute(
            text(
                "SELECT set_config(:statement_name, :statement_value, true), "
                "set_config(:lock_name, :lock_value, true), "
                "set_config(:idle_name, :idle_value, true)"
            ),
            {
                "statement_name": "statement_timeout",
                "statement_value": "8000ms",
                "lock_name": "lock_timeout",
                "lock_value": "2000ms",
                "idle_name": "idle_in_transaction_session_timeout",
                "idle_value": "15000ms",
            },
        )


def get_session(request: Request) -> Iterator[Session]:
    url = request.app.state.settings.sqlalchemy_database_url
    if not url:
        raise HTTPException(status_code=503, detail="Database is not configured")
    with Session(api_engine_for_url(url), info={"api_request": True}) as session:
        yield session
