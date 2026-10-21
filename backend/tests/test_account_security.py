"""Ownership, quota, rollout and rotating session integration tests (fake delivery)."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, select
from sqlalchemy.orm import Session

from app.core.database import Base, get_session
from app.core.settings import Settings
from app.main import create_app
from app.models.accounts import Customer, CustomerSession
from app.models.auth_security import EmailChallenge, SessionLifetime, SpentRefresh, VerifiedEmail
from app.services import account_security, auth_email, device_credentials
from app.services.auth import token_hash

EMAIL = "proof@example.com"
PASSWORD = "12345678"


@pytest.fixture
def security_client(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite+pysqlite:///{(tmp_path / 'proof.db').as_posix()}")
    event.listen(engine, "connect", lambda db, _: db.execute("PRAGMA foreign_keys=ON"))
    Base.metadata.create_all(engine)
    settings = Settings(
        _env_file=None,
        database_url=None,
        rate_limit_enabled=False,
        auth_security_enabled=True,
        email_delivery_enabled=True,
        registration_verification_required=True,
        auth_code_secret="synthetic-secret-" * 3,
        resend_api_key="synthetic-only",
        auth_email_ip_hourly=40,
        auth_email_ip_daily=90,
    )
    app = create_app(settings)

    def sessions():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_session] = sessions
    sent = []
    monkeypatch.setattr(
        auth_email, "send_code", lambda cfg, email, code, id: sent.append((email, code, id)) or True
    )
    clock = [datetime.now(UTC).replace(microsecond=0)]
    monkeypatch.setattr(account_security, "database_now", lambda db: clock[0])
    monkeypatch.setattr(device_credentials, "database_now", lambda db: clock[0])
    with TestClient(app) as client:
        client.engine, client.sent, client.clock = engine, sent, clock
        yield client
    engine.dispose()


def start(client, purpose="registration", email=EMAIL, request_id=None):
    data = {"email": email, "request_id": request_id or str(uuid4())}
    if purpose == "registration":
        data.update(name="Proof", password=PASSWORD)
    return client.post(f"/api/v1/auth/{purpose}/start", json=data)


def finish(client, challenge, purpose="registration", code=None, **kwargs):
    return client.post(
        f"/api/v1/auth/{purpose}/finish",
        json={
            "challenge_id": challenge["challenge_id"],
            "code": code or client.sent[-1][1],
            **kwargs,
        },
    )


def register(client):
    challenge = start(client).json()
    return finish(client, challenge).json()


def bearer(tokens):
    return {"Authorization": "Bearer " + tokens["access_token"]}


def enroll_device(client, tokens, **data):
    return client.post("/api/v1/auth/fingerprint/enroll", json=data, headers=bearer(tokens))


def device_login(client, token):
    return client.post("/api/v1/auth/fingerprint/login", json={"device_token": token})


def test_device_login_survives_logout_without_restoring_revoked_session(security_client):
    client = security_client
    tokens = register(client)
    device = enroll_device(client, tokens).json()
    assert (
        client.post(
            "/api/v1/auth/logout", json={"refresh_token": tokens["refresh_token"]}
        ).status_code
        == 204
    )
    assert client.get("/api/v1/auth/me", headers=bearer(tokens)).status_code == 401
    renewed = device_login(client, device["device_token"])
    assert renewed.status_code == 200
    assert renewed.json()["customer"]["id"] == tokens["customer"]["id"]
    assert renewed.json()["refresh_token"] != tokens["refresh_token"]
    # A saved device credential is not an ordinary access/refresh token.
    assert (
        client.post(
            "/api/v1/auth/refresh", json={"refresh_token": device["device_token"]}
        ).status_code
        == 401
    )
    assert (
        client.get(
            "/api/v1/auth/me", headers={"Authorization": "Bearer " + device["device_token"]}
        ).status_code
        == 401
    )
    assert device_login(client, tokens["refresh_token"]).status_code == 401
    from app.models.auth_security import DeviceCredential

    with Session(client.engine) as db:
        assert db.scalar(select(DeviceCredential)).token_hash == token_hash(device["device_token"])


def test_device_removal_is_scoped_and_replacement_revokes_previous_secret(security_client):
    client = security_client
    tokens = register(client)
    first = enroll_device(client, tokens).json()
    second = enroll_device(client, tokens, credential_id=first["credential_id"]).json()
    assert device_login(client, first["device_token"]).status_code == 401
    assert device_login(client, second["device_token"]).status_code == 200
    other_challenge = start(client, email="different@example.com").json()
    other = finish(client, other_challenge).json()
    assert (
        client.post(
            "/api/v1/auth/fingerprint/remove",
            json={"credential_id": second["credential_id"]},
            headers=bearer(other),
        ).status_code
        == 204
    )
    assert device_login(client, second["device_token"]).status_code == 200
    # An authenticated owner can disable the saved credential independently.
    assert (
        client.post(
            "/api/v1/auth/fingerprint/remove",
            json={"credential_id": second["credential_id"]},
            headers=bearer(tokens),
        ).status_code
        == 204
    )
    assert device_login(client, second["device_token"]).status_code == 401


@pytest.mark.parametrize("operation", ["change", "recovery"])
def test_password_changes_revoke_device_login(security_client, operation):
    client = security_client
    tokens = register(client)
    device = enroll_device(client, tokens).json()
    if operation == "change":
        response = client.post(
            "/api/v1/auth/password",
            json={"current_password": PASSWORD, "password": "nextpass"},
            headers=bearer(tokens),
        )
    else:
        client.clock[0] += timedelta(seconds=121)
        challenge = start(client, "recovery").json()
        response = finish(client, challenge, "recovery", password="nextpass")
    assert response.status_code == 204
    assert device_login(client, device["device_token"]).status_code == 401


def test_device_credential_has_rolling_idle_absolute_deadline_and_five_device_cap(security_client):
    from app.models.auth_security import DeviceCredential

    client = security_client
    tokens = register(client)
    devices = [enroll_device(client, tokens).json() for _ in range(6)]
    with Session(client.engine) as db:
        assert len(db.scalars(select(DeviceCredential)).all()) == 5
        current = db.get(DeviceCredential, devices[-1]["credential_id"])
        absolute = current.absolute_expires_at
    client.clock[0] += timedelta(days=29)
    assert device_login(client, devices[-1]["device_token"]).status_code == 200
    with Session(client.engine) as db:
        row = db.get(DeviceCredential, devices[-1]["credential_id"])
        assert row.absolute_expires_at == absolute
        assert row.expires_at > datetime.now().replace(tzinfo=None) + timedelta(days=55)
    client.clock[0] += timedelta(days=31)
    assert device_login(client, devices[-1]["device_token"]).status_code == 401
    # Idle renewal can never extend the original absolute deadline.
    with Session(client.engine) as db:
        row = db.get(DeviceCredential, devices[-1]["credential_id"])
        row.expires_at = client.clock[0] + timedelta(days=60)
        db.commit()
    client.clock[0] += timedelta(days=31)
    assert device_login(client, devices[-1]["device_token"]).status_code == 401


def test_device_endpoints_disabled_without_touching_new_schema(security_client):
    client = security_client
    tokens = register(client)
    client.app.state.settings.auth_security_enabled = False
    assert enroll_device(client, tokens).status_code == 503
    assert device_login(client, "a" * 43).status_code == 503
    assert client.get("/api/v1/auth/capabilities").json()["fingerprint_login_available"] is False


def test_security_rollback_cannot_change_password_without_revoking_device_credentials(
    security_client,
):
    client = security_client
    tokens = register(client)
    device = enroll_device(client, tokens).json()
    client.app.state.settings.auth_security_enabled = False
    response = client.post(
        "/api/v1/auth/password",
        json={"current_password": PASSWORD, "password": "nextpass"},
        headers=bearer(tokens),
    )
    assert response.status_code == 503
    # Neither password nor credential silently changed during the rollback.
    assert (
        client.post("/api/v1/auth/login", json={"email": EMAIL, "password": PASSWORD}).status_code
        == 200
    )
    client.app.state.settings.auth_security_enabled = True
    assert device_login(client, device["device_token"]).status_code == 200


def test_account_is_created_only_after_single_use_proof(security_client):
    client = security_client
    request_id = str(uuid4())
    response = start(client, request_id=request_id)
    assert response.status_code == 202
    assert response.headers["cache-control"] == "no-store"
    assert start(client, request_id=request_id).json() == response.json()
    assert len(client.sent) == 1
    with Session(client.engine) as db:
        assert db.scalar(select(Customer)) is None
        row = db.scalar(select(EmailChallenge))
        assert row.code_hash != token_hash(client.sent[0][1])
        assert row.password_hash.startswith("$argon2id$")
        assert client.sent[0][1] not in response.text
    assert finish(client, response.json(), code="wrong").status_code == 422
    account = finish(client, response.json())
    assert account.status_code == 201
    assert finish(client, response.json()).status_code == 400
    with Session(client.engine) as db:
        assert db.get(VerifiedEmail, account.json()["customer"]["id"]) is not None
        assert db.scalar(select(EmailChallenge)).password_hash is None
    assert (
        client.post(
            "/api/v1/auth/register",
            json={
                "name": "Bypass",
                "email": "bypass@example.com",
                "password": PASSWORD,
            },
        ).status_code
        == 403
    )


def test_recovery_revokes_all_sessions_and_does_not_log_in(security_client):
    client = security_client
    tokens = register(client)
    client.clock[0] += timedelta(seconds=121)
    response = start(client, "recovery")
    assert response.status_code == 202
    assert finish(client, response.json(), "registration").status_code == 400
    assert finish(client, response.json(), "recovery", password="new pass").status_code == 204
    assert client.get("/api/v1/auth/me", headers=bearer(tokens)).status_code == 401
    assert (
        client.post(
            "/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]}
        ).status_code
        == 401
    )
    assert finish(client, response.json(), "recovery", password="new pass").status_code == 400
    assert (
        client.post("/api/v1/auth/login", json={"email": EMAIL, "password": PASSWORD}).status_code
        == 401
    )
    assert (
        client.post("/api/v1/auth/login", json={"email": EMAIL, "password": "new pass"}).status_code
        == 200
    )


def test_unknown_recovery_has_same_email_and_success_contract(security_client):
    client = security_client
    response = start(client, "recovery")
    assert response.status_code == 202 and len(client.sent) == 1
    assert finish(client, response.json(), "recovery", password=PASSWORD).status_code == 204
    with Session(client.engine) as db:
        assert db.scalar(select(Customer)) is None


def test_wrong_codes_separate_from_sends_and_persist_cooldown(security_client):
    client = security_client
    response = start(client).json()
    wrong = "99999999" if client.sent[0][1] != "99999999" else "00000000"
    for _ in range(4):
        assert finish(client, response, code=wrong).status_code == 400
    limited = finish(client, response, code=wrong)
    assert limited.status_code == 429 and int(limited.headers["retry-after"]) == 3600
    client.clock[0] += timedelta(seconds=121)
    assert start(client).status_code == 429
    assert len(client.sent) == 1
    client.clock[0] += timedelta(hours=1)
    assert start(client).status_code == 202


def test_expired_and_superseded_codes_cannot_be_reused(security_client):
    client = security_client
    first = start(client).json()
    code = client.sent[-1][1]
    client.clock[0] += timedelta(seconds=121)
    second = start(client).json()
    assert finish(client, first, code=code).status_code == 400
    client.clock[0] += timedelta(minutes=11)
    assert finish(client, second).status_code == 400


def test_interval_hourly_daily_limits_and_explicit_retry(security_client):
    client = security_client
    for _ in range(3):
        assert start(client).status_code == 202
        interval = start(client)
        assert interval.status_code == 429
        assert int(interval.headers["retry-after"]) >= 120
        client.clock[0] += timedelta(seconds=121)
    assert start(client).status_code == 429
    client.clock[0] += timedelta(hours=1)
    for _ in range(2):
        assert start(client).status_code == 202
        client.clock[0] += timedelta(seconds=121)
    assert start(client).status_code == 429
    assert len(client.sent) == 5
    client.clock[0] += timedelta(days=1)
    assert start(client).status_code == 202


def test_global_budget_applies_to_different_ips_and_failed_delivery(security_client, monkeypatch):
    client = security_client
    client.app.state.settings.auth_email_daily_budget = 2
    monkeypatch.setattr(auth_email, "send_code", lambda *args: False)
    assert start(client, "recovery", "one@example.com").status_code == 202
    assert start(client, "recovery", "two@example.com").status_code == 202
    blocked = start(client, "recovery", "three@example.com")
    assert blocked.status_code == 429
    with Session(client.engine) as db:
        assert len(db.scalars(select(EmailChallenge)).all()) == 2
        assert all(row.delivery == "failed" for row in db.scalars(select(EmailChallenge)))


def test_idempotency_input_is_bound_and_does_not_retry_network(security_client):
    client = security_client
    request_id = str(uuid4())
    assert start(client, request_id=request_id).status_code == 202
    assert start(client, email="other@example.com", request_id=request_id).status_code == 409
    assert (
        client.post(
            "/api/v1/auth/registration/start",
            json={
                "email": EMAIL,
                "name": "Proof",
                "password": "changed password",
                "request_id": request_id,
            },
        ).status_code
        == 409
    )
    client.clock[0] += timedelta(minutes=11)
    assert start(client, request_id=request_id).json()["expires_in"] == 0
    assert len(client.sent) == 1


def test_delivery_kill_switch_never_calls_provider(security_client):
    client = security_client
    client.app.state.settings.email_delivery_enabled = False
    assert start(client).status_code == 503
    assert not client.sent
    assert client.get("/api/v1/auth/capabilities").json()["email_available"] is False


def test_shared_ip_allowance_is_separate_from_address_and_global(security_client):
    client = security_client
    settings = client.app.state.settings
    settings.auth_email_ip_hourly = 2
    settings.auth_email_ip_daily = 3
    assert start(client, "recovery", "first@example.com").status_code == 202
    assert start(client, "recovery", "second@example.com").status_code == 202
    assert start(client, "recovery", "third@example.com").status_code == 429
    client.clock[0] += timedelta(hours=1, seconds=1)
    assert start(client, "recovery", "third@example.com").status_code == 202
    assert start(client, "recovery", "fourth@example.com").status_code == 429
    assert len(client.sent) == 3


def test_authenticated_legacy_email_proof_keeps_password_access(security_client):
    client = security_client
    client.app.state.settings.auth_security_enabled = False
    client.app.state.settings.registration_verification_required = False
    tokens = client.post(
        "/api/v1/auth/register",
        json={
            "email": EMAIL,
            "name": "Legacy",
            "password": PASSWORD,
        },
    ).json()
    client.app.state.settings.auth_security_enabled = True
    response = client.post(
        "/api/v1/auth/verification/start",
        headers=bearer(tokens),
        json={
            "email": "ignored@example.com",
            "request_id": str(uuid4()),
        },
    )
    assert response.status_code == 202
    assert client.sent[-1][0] == EMAIL
    assert (
        client.post(
            "/api/v1/auth/verification/finish",
            headers=bearer(tokens),
            json={
                "challenge_id": response.json()["challenge_id"],
                "code": client.sent[-1][1],
            },
        ).status_code
        == 204
    )
    assert client.get("/api/v1/auth/email-status", headers=bearer(tokens)).json()["verified"]
    assert (
        client.post("/api/v1/auth/login", json={"email": EMAIL, "password": PASSWORD}).status_code
        == 200
    )


def test_rolling_sessions_absolute_cap_and_replay_revokes_family(security_client):
    client = security_client
    tokens = register(client)
    with Session(client.engine) as db:
        row = db.scalar(select(CustomerSession))
        row.expires_at = client.clock[0] + timedelta(days=1)
        lifetime = db.get(SessionLifetime, row.id)
        lifetime.absolute_expires_at = client.clock[0] + timedelta(days=7)
        db.commit()
    rotated = client.post("/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert rotated.status_code == 200
    with Session(client.engine) as db:
        assert account_security.utc(db.scalar(select(CustomerSession)).expires_at) == client.clock[
            0
        ] + timedelta(days=7)
        assert db.get(SpentRefresh, token_hash(tokens["refresh_token"])) is not None
    assert (
        client.post(
            "/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]}
        ).status_code
        == 401
    )
    assert client.get("/api/v1/auth/me", headers=bearer(rotated.json())).status_code == 401


def test_legacy_session_adopts_policy_without_claiming_email_verified(security_client):
    client = security_client
    client.app.state.settings.auth_security_enabled = False
    client.app.state.settings.registration_verification_required = False
    tokens = client.post(
        "/api/v1/auth/register", json={"email": EMAIL, "name": "Legacy", "password": PASSWORD}
    ).json()
    client.app.state.settings.auth_security_enabled = True
    assert (
        client.get("/api/v1/auth/email-status", headers=bearer(tokens)).json()["verified"] is False
    )
    response = client.post("/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert response.status_code == 200
    with Session(client.engine) as db:
        assert db.scalar(select(SessionLifetime)) is not None


def test_password_change_checks_current_password_and_invalidates_sessions(security_client):
    client = security_client
    tokens = register(client)
    headers = bearer(tokens)
    assert (
        client.post(
            "/api/v1/auth/password",
            headers=headers,
            json={"current_password": "wrong", "password": "nextpass"},
        ).status_code
        == 400
    )
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 200
    assert (
        client.post(
            "/api/v1/auth/password",
            headers=headers,
            json={"current_password": PASSWORD, "password": "nextpass"},
        ).status_code
        == 204
    )
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 401


def test_opted_out_schema_is_not_required_and_version_policy_is_reversible(tmp_path):
    engine = create_engine(f"sqlite+pysqlite:///{(tmp_path / 'legacy.db').as_posix()}")
    for table in (Customer.__table__, CustomerSession.__table__):
        table.create(engine)
    settings = Settings(_env_file=None, database_url=None, rate_limit_enabled=False)
    app = create_app(settings)

    def sessions():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_session] = sessions
    with TestClient(app) as client:
        data = {"email": EMAIL, "name": "Legacy", "password": PASSWORD}
        assert client.post("/api/v1/auth/register", json=data).status_code == 201
        assert client.get("/api/v1/client-policy").json() == {
            "minimum_android_build": 0,
            "enforced": False,
        }
        settings.minimum_android_build = 26
        settings.minimum_android_enforced = True
        assert client.get("/api/v1/auth/me").status_code == 426
        assert (
            client.get(
                "/api/v1/auth/me",
                headers={"X-CraveWise-Platform": "android", "X-CraveWise-Build": "25"},
            ).status_code
            == 426
        )
        assert (
            client.get(
                "/api/v1/auth/me",
                headers={"X-CraveWise-Platform": "android", "X-CraveWise-Build": "26"},
            ).status_code
            == 401
        )
        assert client.get("/api/v1/auth/capabilities").status_code == 200
        assert client.get("/health").status_code == 200
        settings.minimum_android_enforced = False
        assert (
            client.post(
                "/api/v1/auth/login", json={"email": EMAIL, "password": PASSWORD}
            ).status_code
            == 200
        )
    engine.dispose()
