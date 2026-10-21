import json
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.database import Base, get_session
from app.main import create_app
from app.models.accounts import Customer, CustomerSession
from app.services.auth import passwords, token_hash

PASSWORD = "a useful long passphrase"


def test_login_sessions_are_bounded_and_oldest_tokens_revoked(auth_client):
    first = register(auth_client)
    sessions = []
    for _ in range(6):
        response = auth_client.post(
            "/api/v1/auth/login",
            json={
                "email": "alex@example.com",
                "password": PASSWORD,
            },
        )
        assert response.status_code == 200
        sessions.append(response.json())
    with Session(auth_client.auth_engine) as db:
        assert len(db.scalars(select(CustomerSession)).all()) == 5
    assert auth_client.get("/api/v1/auth/me", headers=bearer(first)).status_code == 401
    assert auth_client.get("/api/v1/auth/me", headers=bearer(sessions[-1])).status_code == 200


ACCOUNT = {"name": "  Alex   Chen ", "email": " Alex@Example.COM ", "password": PASSWORD}


@pytest.fixture
def auth_client(tmp_path):
    engine = create_engine(f"sqlite+pysqlite:///{(tmp_path / 'auth.db').as_posix()}")
    Base.metadata.create_all(engine)
    app = create_app(Settings(_env_file=None, database_url=None))

    def session():
        with Session(engine) as db:
            yield db

    app.dependency_overrides[get_session] = session
    with TestClient(app) as client:
        client.auth_engine = engine
        yield client
    engine.dispose()


def register(client):
    response = client.post("/api/v1/auth/register", json=ACCOUNT)
    assert response.status_code == 201
    assert response.headers["cache-control"] == "no-store"
    return response.json()


def bearer(tokens):
    return {"Authorization": f"Bearer {tokens['access_token']}"}


def test_registration_normalizes_and_persists_only_safe_hashes(auth_client):
    tokens = register(auth_client)
    assert tokens["customer"] == {"id": 1, "name": "Alex Chen", "email": "alex@example.com"}
    assert tokens["expires_in"] == 900
    assert tokens["token_type"] == "bearer"
    assert PASSWORD not in str(tokens)
    with Session(auth_client.auth_engine) as db:
        customer = db.scalar(select(Customer))
        row = db.scalar(select(CustomerSession))
        assert customer.password_hash.startswith("$argon2id$")
        assert passwords.verify(PASSWORD, customer.password_hash)
        assert PASSWORD not in customer.password_hash
        assert row.access_token_hash == token_hash(tokens["access_token"])
        assert row.refresh_token_hash == token_hash(tokens["refresh_token"])
        assert tokens["refresh_token"] not in row.refresh_token_hash


def test_normalized_duplicate_registration_is_rejected(auth_client):
    register(auth_client)
    response = auth_client.post(
        "/api/v1/auth/register", json={**ACCOUNT, "email": "alex@example.com"}
    )
    assert response.status_code == 409
    assert PASSWORD not in response.text
    with Session(auth_client.auth_engine) as db:
        assert len(db.scalars(select(Customer)).all()) == 1


@pytest.mark.parametrize("encoding", ["utf-8", "utf-16", "utf-32"])
def test_email_aliases_share_login_quota_without_revoking_existing_sessions(auth_client, encoding):
    existing = register(auth_client)
    auth_client.app.state.settings.login_account_rate_limit = 2
    for email in ["First <ALEX@EXAMPLE.COM>", "Second <alex@example.com>"]:
        response = auth_client.post(
            "/api/v1/auth/login",
            content=json.dumps({"email": email, "password": PASSWORD}).encode(encoding),
            headers={"Content-Type": "application/json"},
        )
        assert response.status_code == 200
        assert response.json()["customer"] == existing["customer"]
    blocked = auth_client.post(
        "/api/v1/auth/login",
        content=json.dumps({"email": "alex@example.com", "password": PASSWORD}).encode(encoding),
        headers={"Content-Type": "application/json"},
    )
    assert blocked.status_code == 429
    assert int(blocked.headers["retry-after"]) > 60
    assert auth_client.get("/api/v1/auth/me", headers=bearer(existing)).status_code == 200


@pytest.mark.parametrize("invalid", [{}, {"email": 123}, {"password": ""}])
def test_invalid_login_does_not_consume_the_validated_account_quota(auth_client, invalid):
    register(auth_client)
    auth_client.app.state.settings.login_account_rate_limit = 1
    response = auth_client.post("/api/v1/auth/login", json={"email": "alex@example.com", **invalid})
    assert response.status_code == 422
    assert (
        auth_client.post(
            "/api/v1/auth/login", json={"email": "alex@example.com", "password": PASSWORD}
        ).status_code
        == 200
    )


def test_login_and_private_name_update(auth_client):
    register(auth_client)
    result = auth_client.post(
        "/api/v1/auth/login", json={"email": "ALEX@EXAMPLE.COM", "password": PASSWORD}
    )
    assert result.status_code == 200
    tokens = result.json()
    response = auth_client.get("/api/v1/auth/me", headers=bearer(tokens))
    assert set(response.json()) == {"id", "name", "email"}
    updated = auth_client.patch(
        "/api/v1/auth/me", headers=bearer(tokens), json={"name": "  Mei  Lin "}
    )
    assert updated.json()["name"] == "Mei Lin"
    assert auth_client.get("/api/v1/auth/me", headers=bearer(tokens)).json()["name"] == "Mei Lin"
    assert (
        auth_client.patch(
            "/api/v1/auth/me", headers=bearer(tokens), json={"email": "new@example.com"}
        ).status_code
        == 422
    )


@pytest.mark.parametrize("email", ["alex@example.com", "missing@example.com"])
def test_wrong_credentials_have_same_safe_error(auth_client, email):
    register(auth_client)
    response = auth_client.post(
        "/api/v1/auth/login", json={"email": email, "password": "incorrect"}
    )
    assert response.status_code == 401
    assert response.json() == {"detail": "Email or password is incorrect"}


@pytest.mark.parametrize(
    "headers", [{}, {"Authorization": "Bearer forged"}, {"Authorization": "Basic abc"}]
)
def test_me_and_update_require_a_valid_session(auth_client, headers):
    assert auth_client.get("/api/v1/auth/me", headers=headers).status_code == 401
    assert (
        auth_client.patch("/api/v1/auth/me", headers=headers, json={"name": "Mei"}).status_code
        == 401
    )


def test_access_expiry_rotation_replay_and_absolute_refresh_expiry(auth_client):
    tokens = register(auth_client)
    with Session(auth_client.auth_engine) as db:
        row = db.scalar(select(CustomerSession))
        original_expiry = row.expires_at
        row.access_expires_at = datetime.now(UTC) - timedelta(seconds=1)
        db.commit()
    assert auth_client.get("/api/v1/auth/me", headers=bearer(tokens)).status_code == 401
    response = auth_client.post(
        "/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]}
    )
    assert response.status_code == 200
    rotated = response.json()
    assert rotated["access_token"] != tokens["access_token"]
    assert rotated["refresh_token"] != tokens["refresh_token"]
    assert auth_client.get("/api/v1/auth/me", headers=bearer(rotated)).status_code == 200
    assert (
        auth_client.post(
            "/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]}
        ).status_code
        == 401
    )
    with Session(auth_client.auth_engine) as db:
        row = db.scalar(select(CustomerSession))
        assert row.expires_at == original_expiry
        row.expires_at = datetime.now(UTC) - timedelta(seconds=1)
        db.commit()
    assert (
        auth_client.post(
            "/api/v1/auth/refresh", json={"refresh_token": rotated["refresh_token"]}
        ).status_code
        == 401
    )
    assert auth_client.get("/api/v1/auth/me", headers=bearer(rotated)).status_code == 401


def test_logout_immediately_revokes_both_tokens_and_is_idempotent(auth_client):
    tokens = register(auth_client)
    body = {"refresh_token": tokens["refresh_token"]}
    for _ in range(2):
        assert auth_client.post("/api/v1/auth/logout", json=body).status_code == 204
    assert auth_client.get("/api/v1/auth/me", headers=bearer(tokens)).status_code == 401
    assert auth_client.post("/api/v1/auth/refresh", json=body).status_code == 401


def test_customer_cannot_read_or_modify_another_customer(auth_client):
    first = register(auth_client)
    other = auth_client.post(
        "/api/v1/auth/register", json={**ACCOUNT, "email": "other@example.com", "name": "Other"}
    ).json()
    auth_client.patch("/api/v1/auth/me", json={"name": "First"}, headers=bearer(first))
    assert auth_client.get("/api/v1/auth/me", headers=bearer(other)).json()["name"] == "Other"


@pytest.mark.parametrize(
    "invalid",
    [
        {"password": "tiny-secret"},
        {"email": "bad"},
        {"name": " "},
        {"password": "x" * 129},
        {"role": "admin"},
    ],
)
def test_auth_validation_never_echoes_credentials(auth_client, invalid):
    response = auth_client.post("/api/v1/auth/register", json={**ACCOUNT, **invalid})
    assert response.status_code == 422
    assert PASSWORD not in response.text
    assert "tiny-secret" not in response.text
    assert all("input" not in item for item in response.json()["detail"])


def test_auth_limits_share_login_registration_scope_and_recover(auth_client):
    app = auth_client.app
    app.state.settings.auth_rate_limit = 2
    app.state.settings.auth_session_rate_limit = 1
    now = [0.0]
    app.state.limiter.clock = lambda: now[0]
    assert auth_client.post("/api/v1/auth/login", json={}).status_code == 422
    assert auth_client.post("/api/v1/auth/register", json={}).status_code == 422
    response = auth_client.post(
        "/api/v1/auth/login", json={}, headers={"Origin": "http://localhost:3000"}
    )
    assert response.status_code == 429
    assert response.headers["retry-after"] == "60"
    assert response.headers["access-control-allow-origin"] == "http://localhost:3000"
    assert auth_client.get("/api/v1/auth/me").status_code == 401
    assert auth_client.post("/api/v1/auth/refresh", json={}).status_code == 429
    assert auth_client.get("/health").status_code == 200
    now[0] = 60
    assert auth_client.post("/api/v1/auth/login", json={}).status_code == 422


def test_auth_database_unavailable_has_safe_error():
    with TestClient(create_app(Settings(_env_file=None, database_url=None))) as client:
        response = client.post("/api/v1/auth/register", json=ACCOUNT)
        assert response.status_code == 503
        assert PASSWORD not in response.text
