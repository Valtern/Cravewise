"""Opt-in PostgreSQL permission tests; only a fresh local synthetic database."""

import os
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import psycopg
import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from pwdlib import PasswordHash
from pwdlib.hashers.argon2 import Argon2Hasher
from sqlalchemy import create_engine, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import DBAPIError, InvalidRequestError
from sqlalchemy.orm import Session

from alembic import command
from app.core.config import get_settings
from app.core.database import Base, api_engine_for_url
from app.core.settings import Settings
from app.data.price_sync import (
    PRICE_URLS,
    derive_references,
    parse_prices,
    pricing_coverage,
    save_source,
)
from app.data.seed_catalog import load_catalog, seed_catalog
from app.main import create_app
from app.models import ImportedRecipe, Recipe
from app.repositories.recipes import SERVING_DATA_KEYS, list_recipe_candidates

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
    # Exercise the actual migration chain on the disposable PostgreSQL instance.
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("DATABASE_URL", url.render_as_string(hide_password=False))
        get_settings.cache_clear()
        config = Config(str(Path(__file__).parents[1] / "alembic.ini"))
        command.upgrade(config, "head")
        command.check(config)
        get_settings.cache_clear()
    with admin.begin() as connection:
        connection.exec_driver_sql(
            (Path(__file__).parents[1] / "ops/runtime_roles.sql").read_text()
        )
        connection.exec_driver_sql(
            (Path(__file__).parents[1] / "ops/account_security_grants.sql").read_text()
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


def test_postgres_security_admission_rotation_replay_and_recovery_as_runtime_role(
    roles, monkeypatch
):
    from fastapi import HTTPException
    from sqlalchemy import select

    from app.models.accounts import CustomerSession
    from app.models.auth_security import EmailChallenge
    from app.services import account_security, auth, auth_email, device_credentials

    _admin, api, _price = roles
    settings = Settings(
        _env_file=None,
        auth_security_enabled=True,
        email_delivery_enabled=True,
        registration_verification_required=True,
        auth_code_secret="synthetic-secret-" * 3,
        resend_api_key="synthetic-only",
        auth_email_daily_budget=1,
    )
    sent = []
    monkeypatch.setattr(
        auth_email, "send_code", lambda cfg, email, code, id: sent.append((code, id)) or True
    )
    request_id = str(uuid4())

    def send(index):
        with Session(api) as db:
            return account_security.start(
                db,
                settings,
                purpose="registration",
                email="concurrency@example.com",
                request_id=request_id,
                ip=f"192.0.2.{index}",
                name="Concurrent",
                password="12345678",
            )

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(send, range(4)))
    # Different IP does not change payload idempotency or multiply billable sends.
    assert len(sent) == 1
    assert len({result.challenge_id for result in results}) == 1
    with Session(api) as db:
        with pytest.raises(HTTPException) as failure:
            account_security.start(
                db,
                settings,
                purpose="recovery",
                email="another@example.com",
                request_id=str(uuid4()),
                ip="192.0.2.99",
            )
        assert failure.value.status_code == 429
    with Session(api) as db:
        tokens = account_security.finish_registration(
            db, settings, results[0].challenge_id, sent[0][0]
        )
    with Session(api) as db:
        customer = auth.current_customer(db, tokens.access_token)
        device = device_credentials.enroll(db, customer, tokens.access_token, settings)
    with Session(api) as db:
        device_session = device_credentials.login(db, device["device_token"], settings)
        auth.logout(db, device_session.refresh_token, settings)
    with Session(api) as db:
        # Ordinary logout preserves the independently authorized device credential.
        device_session = device_credentials.login(db, device["device_token"], settings)
        auth.logout(db, device_session.refresh_token, settings)

    def rotate(_):
        with Session(api) as db:
            try:
                return auth.refresh(db, tokens.refresh_token, settings)
            except HTTPException as error:
                return error.status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        rotations = list(pool.map(rotate, range(2)))
    assert sum(isinstance(result, int) and result == 401 for result in rotations) == 1
    with Session(api) as db:
        assert (
            db.scalar(
                select(CustomerSession).where(CustomerSession.customer_id == tokens.customer.id)
            )
            is None
        )
        # Test-only advancing the recorded event avoids a real 2-minute test wait.
        db.execute(
            text("UPDATE auth_email_challenges SET created_at=created_at-interval '3 hours'")
        )
        db.commit()
    settings.auth_email_daily_budget = 40
    with Session(api) as db:
        recover = account_security.start(
            db,
            settings,
            purpose="recovery",
            email="concurrency@example.com",
            request_id=str(uuid4()),
            ip="192.0.2.1",
        )
    with Session(api) as db:
        account_security.finish_recovery(
            db, settings, recover.challenge_id, sent[-1][0], "nextpass"
        )
    with Session(api) as db:
        with pytest.raises(HTTPException) as rejected:
            device_credentials.login(db, device["device_token"], settings)
        assert rejected.value.status_code == 401
    with Session(api) as db:
        assert (
            auth.login(db, "concurrency@example.com", "nextpass", settings).customer.id
            == tokens.customer.id
        )
        assert db.scalar(
            select(EmailChallenge).where(EmailChallenge.id == recover.challenge_id)
        ).consumed


@pytest.mark.parametrize(
    "table",
    [
        "auth_email_challenges",
        "auth_abuse",
        "auth_verified_emails",
        "auth_session_lifetimes",
        "auth_spent_refresh",
        "auth_device_credentials",
    ],
)
def test_price_role_cannot_read_or_mutate_account_security(roles, table):
    with roles[2].connect() as connection:
        for statement in (f"SELECT * FROM {table} LIMIT 0", f"DELETE FROM {table} WHERE false"):
            with pytest.raises(DBAPIError) as failure:
                connection.exec_driver_sql(statement)
            assert isinstance(failure.value.orig, psycopg.errors.InsufficientPrivilege)
            connection.rollback()


@pytest.mark.parametrize(
    "payload",
    [
        {
            "quality_review": {"policy": "fixture"},
            "license": {"name": "Public fixture"},
            "semantic_metadata": {"native_title": "料理"},
            "curation": {"uncertain_restrictions": ["soy"]},
            "original_source": {"text": "immutable archive " * 10000},
        },
        {},
        ["malformed metadata"],
        None,
        "scalar metadata",
        7,
    ],
)
def test_postgres_serving_projection_matches_fields_and_keeps_archive_deferred(roles, payload):
    admin, api, _ = roles
    with Session(admin) as session, session.begin():
        recipe = Recipe(
            name="Projection fixture", instructions="Public synthetic fixture.", is_active=True
        )
        recipe.import_record = ImportedRecipe(
            source="fixture",
            external_id="projection-" + uuid4().hex,
            source_url="https://example.test/fixture",
            fetched_at=NOW,
            content_hash="c" * 64,
            data=payload,
        )
        session.add(recipe)
        session.flush()
        rid = recipe.id
    try:
        with Session(api) as session:
            recipes = list_recipe_candidates(session, serving=True)
            source = next(r.import_record for r in recipes if r.id == rid)
            expected = {
                key: payload.get(key) if isinstance(payload, dict) else None
                for key in SERVING_DATA_KEYS
            }
            assert source.operational_data == expected
            with pytest.raises(InvalidRequestError):
                _ = source.data
            assert not session.new and not session.dirty
        with Session(admin) as session:
            assert (
                session.scalar(select(ImportedRecipe).where(ImportedRecipe.recipe_id == rid)).data
                == payload
            )
    finally:
        with Session(admin) as session, session.begin():
            session.delete(session.get(Recipe, rid))


def test_postgres_batched_api_limits_reapply_after_commit(roles):
    _, api, _ = roles
    engine = api_engine_for_url(api.url.render_as_string(hide_password=False))
    with Session(engine, info={"api_request": True}) as session:
        for _ in range(2):
            assert session.scalar(text("SHOW statement_timeout")) == "8s"
            assert session.scalar(text("SHOW lock_timeout")) == "2s"
            assert session.scalar(text("SHOW idle_in_transaction_session_timeout")) == "15s"
            session.commit()
