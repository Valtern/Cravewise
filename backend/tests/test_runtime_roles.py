"""Opt-in PostgreSQL permission tests; only a fresh local synthetic database."""

import os
from datetime import UTC, datetime
from pathlib import Path

import psycopg
import pytest
from fastapi.testclient import TestClient
from pwdlib import PasswordHash
from pwdlib.hashers.argon2 import Argon2Hasher
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.database import Base, api_engine_for_url
from app.data.price_sync import (
    PRICE_URLS,
    derive_references,
    parse_prices,
    pricing_coverage,
    save_source,
)
from app.data.seed_catalog import load_catalog, seed_catalog
from app.main import create_app

LOCAL_URL = os.getenv("CRAVEWISE_LOCAL_POSTGRES_URL")
pytestmark = pytest.mark.skipif(not LOCAL_URL, reason="Requires fresh local synthetic PostgreSQL")
PASSWORD = "synthetic account test passphrase"
NOW = datetime(2026, 10, 5, 12, tzinfo=UTC)


@pytest.fixture(scope="module")
def roles():
    url = make_url(LOCAL_URL)
    assert url.host in {"127.0.0.1", "localhost", "::1"}
    assert url.port in {5432, 55438} and url.database == "neondb"
    admin = create_engine(url.set(drivername="postgresql+psycopg"))
    with admin.connect() as connection:
        assert (
            connection.scalar(text("SELECT count(*) FROM pg_tables WHERE schemaname='public'")) == 0
        ), "Permission tests require an empty database; refusing existing data"
    Base.metadata.create_all(admin)
    with admin.begin() as connection:
        connection.exec_driver_sql("CREATE TABLE alembic_version (version_num varchar PRIMARY KEY)")
        connection.exec_driver_sql(
            (Path(__file__).parents[1] / "ops/runtime_roles.sql").read_text()
        )
        for role in ("cravewise_api", "cravewise_price_sync"):
            # These fixed credentials exist only in the isolated local test cluster.
            connection.exec_driver_sql(
                f"ALTER ROLE {role} LOGIN PASSWORD 'synthetic-role-password'"
            )
    with Session(admin) as session, session.begin():
        seed_catalog(session, load_catalog())
    api = create_engine(
        url.set(
            drivername="postgresql+psycopg",
            username="cravewise_api",
            password="synthetic-role-password",
        )
    )
    price = create_engine(
        url.set(
            drivername="postgresql+psycopg",
            username="cravewise_price_sync",
            password="synthetic-role-password",
        )
    )
    yield admin, api, price
    api_engine_for_url(api.url.render_as_string(hide_password=False)).dispose()
    api.dispose()
    price.dispose()
    Base.metadata.drop_all(admin)
    with admin.begin() as connection:
        connection.exec_driver_sql("DROP TABLE alembic_version")
        connection.exec_driver_sql("DROP OWNED BY cravewise_api, cravewise_price_sync")
        connection.exec_driver_sql("DROP ROLE cravewise_api, cravewise_price_sync")
    admin.dispose()


def test_api_role_supports_auth_rehash_sessions_and_preferences(roles):
    admin, api, _price = roles
    url = api.url.render_as_string(hide_password=False)
    app = create_app(Settings(_env_file=None, database_url=url))
    with TestClient(app) as client:
        registered = client.post(
            "/api/v1/auth/register",
            json={
                "name": "Synthetic Permission Test",
                "email": "permissions@example.com",
                "password": PASSWORD,
            },
        )
        assert registered.status_code == 201
        old_hash = PasswordHash((Argon2Hasher(time_cost=1, memory_cost=8192),)).hash(PASSWORD)
        with admin.begin() as connection:
            connection.execute(text("UPDATE customers SET password_hash=:hash"), {"hash": old_hash})
        logged_in = client.post(
            "/api/v1/auth/login",
            json={
                "email": " PERMISSIONS@EXAMPLE.COM ",
                "password": PASSWORD,
            },
        )
        assert logged_in.status_code == 200
        tokens = logged_in.json()
        headers = {"Authorization": "Bearer " + tokens["access_token"]}
        assert client.get("/api/v1/auth/me", headers=headers).status_code == 200
        assert (
            client.patch(
                "/api/v1/auth/me", headers=headers, json={"name": "Updated synthetic name"}
            ).status_code
            == 200
        )
        assert client.get("/api/v1/auth/preferences", headers=headers).status_code == 200
        preferences = {"pantry": [], "budget": 0, "restrictions": []}
        assert (
            client.put("/api/v1/auth/preferences", headers=headers, json=preferences).status_code
            == 200
        )
        preferences["budget"] = 50
        assert (
            client.put("/api/v1/auth/preferences", headers=headers, json=preferences).status_code
            == 200
        )
        refreshed = client.post(
            "/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]}
        )
        assert refreshed.status_code == 200
        current = refreshed.json()
        assert (
            client.post(
                "/api/v1/auth/logout", json={"refresh_token": current["refresh_token"]}
            ).status_code
            == 204
        )
        assert (
            client.get(
                "/api/v1/auth/me", headers={"Authorization": "Bearer " + current["access_token"]}
            ).status_code
            == 401
        )
        assert client.get("/api/v1/recipes?limit=1").status_code == 200
    with admin.connect() as connection:
        assert connection.scalar(text("SELECT password_hash FROM customers")) != old_hash


def test_price_role_imports_and_replaces_current_reference_without_account_access(roles):
    _admin, _api, price = roles
    for amount in ("60", "72"):
        rows = [{"市場名稱": "Synthetic market", "訪價日期": "20261004", "胡蘿蔔": amount}]
        observations, _ = parse_prices("taichung", rows, NOW)
        references, _ = derive_references(observations, NOW)
        with Session(price) as session, session.begin():
            result = save_source(
                session,
                "taichung",
                PRICE_URLS["taichung"],
                {"rows": rows},
                observations,
                references,
                NOW,
            )
            assert result["references_added"] == 1
            assert pricing_coverage(session, NOW)
    with price.connect() as connection:
        assert (
            connection.scalar(text("SELECT count(*) FROM daily_price_references WHERE is_current"))
            == 1
        )
        assert connection.scalar(text("SELECT count(*) FROM daily_price_references")) == 2


@pytest.mark.parametrize(
    "index,statement",
    [
        (1, "UPDATE recipes SET name=name WHERE false"),
        (1, "DELETE FROM customers WHERE false"),
        (1, "UPDATE customers SET email=email WHERE false"),
        (1, "SELECT * FROM price_source_rows LIMIT 0"),
        (1, "UPDATE alembic_version SET version_num=version_num WHERE false"),
        (1, "TRUNCATE customer_sessions"),
        (2, "SELECT * FROM customers LIMIT 0"),
        (2, "SELECT * FROM customer_sessions LIMIT 0"),
        (2, "SELECT * FROM customer_preferences LIMIT 0"),
        (2, "DELETE FROM price_source_rows WHERE false"),
        (2, "UPDATE ingredient_prices SET source=source WHERE false"),
        (2, "UPDATE daily_price_references SET data=data WHERE false"),
        (2, "SELECT nextval('customers_id_seq')"),
    ],
)
def test_roles_reject_unneeded_table_privileges(roles, index, statement):
    with roles[index].connect() as connection:
        try:
            with pytest.raises(DBAPIError) as failure:
                connection.exec_driver_sql(statement)
            assert isinstance(failure.value.orig, psycopg.errors.InsufficientPrivilege)
        finally:
            connection.rollback()


@pytest.mark.parametrize("index", [1, 2])
def test_runtime_roles_have_no_administrative_or_schema_authority(roles, index):
    with roles[index].connect() as connection:
        assert connection.execute(
            text("""
            SELECT rolsuper,rolcreatedb,rolcreaterole,rolreplication,rolbypassrls
            FROM pg_roles WHERE rolname=current_user
        """)
        ).one() == (False, False, False, False, False)
        assert (
            connection.scalar(
                text(
                    "SELECT count(*) FROM pg_auth_members WHERE member="
                    "(SELECT oid FROM pg_roles WHERE rolname=current_user)"
                )
            )
            == 0
        )
        assert not connection.scalar(
            text("SELECT has_schema_privilege(current_user,'public','CREATE')")
        )
        assert not connection.scalar(
            text("SELECT has_database_privilege(current_user,current_database(),'CREATE')")
        )
        for statement in (
            "CREATE TABLE public.permission_escape(id int)",
            "CREATE ROLE permission_escape",
            "SET ROLE postgres",
        ):
            try:
                with pytest.raises(DBAPIError) as failure:
                    connection.exec_driver_sql(statement)
                assert isinstance(failure.value.orig, psycopg.errors.InsufficientPrivilege)
            finally:
                connection.rollback()
