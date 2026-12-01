import asyncio
import json
from unittest.mock import Mock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core import security
from app.core.database import api_transaction_limits
from app.core.security import APISafeguards, FixedWindowLimiter
from app.core.settings import Settings
from app.main import create_app
from app.schemas.auth import LoginRequest


def test_public_docs_are_closed_and_can_be_enabled_locally():
    for enabled in (False, True):
        client = TestClient(create_app(Settings(_env_file=None, api_docs_enabled=enabled)))
        assert client.get("/docs").status_code == (200 if enabled else 404)
        assert client.get("/openapi.json").status_code == 200
        assert client.get("/redoc").status_code == 404


def test_large_json_is_compressed_without_changing_response(catalog_client):
    compressed = catalog_client.get(
        "/api/v1/ingredients?limit=100", headers={"Accept-Encoding": "gzip"}
    )
    plain = catalog_client.get(
        "/api/v1/ingredients?limit=100", headers={"Accept-Encoding": "identity"}
    )
    assert compressed.json() == plain.json()
    assert compressed.headers["content-encoding"] == "gzip"
    assert int(compressed.headers["content-length"]) < len(plain.content)


@pytest.mark.parametrize(
    "path,setting",
    [
        ("/api/v1/recommendations", "global_recommendation_rate_limit"),
        ("/api/v1/auth/register", "global_auth_rate_limit"),
    ],
)
def test_global_quota_survives_rotating_client_addresses(path, setting):
    client = TestClient(
        create_app(
            Settings(
                _env_file=None,
                railway_environment_id="test",
                **{setting: 3},
            )
        )
    )
    for n in range(6):
        response = client.post(path, json={}, headers={"X-Real-IP": f"192.0.2.{n}"})
        assert response.status_code == (503 if n < 3 else 429)
    assert client.get("/health").status_code != 429


@pytest.mark.parametrize(
    "method,path,setting",
    [
        ("POST", "/api/v1/recommendations", "recommendation_rate_limit"),
        ("POST", "/api/v1/auth/register", "auth_rate_limit"),
        ("GET", "/api/v1/ingredients", "read_rate_limit"),
        ("POST", "/api/v1/auth/refresh", "auth_session_rate_limit"),
    ],
)
def test_client_rejections_do_not_spend_shared_budgets(method, path, setting):
    app = FastAPI()

    @app.api_route(path, methods=[method])
    async def downstream():
        return {"ok": True}

    now = [0.0]
    guard = APISafeguards(
        app,
        settings=Settings(
            _env_file=None,
            railway_environment_id="test",
            global_api_rate_limit=3,
            global_auth_rate_limit=3,
            global_recommendation_rate_limit=3,
            **{setting: 1},
        ),
        limiter=FixedWindowLimiter(60, clock=lambda: now[0]),
    )
    with TestClient(guard) as client:
        for attempt in range(8):
            response = client.request(method, path, headers={"X-Real-IP": "192.0.2.1"})
            assert response.status_code == (200 if attempt == 0 else 429)
            if attempt:
                assert response.headers["retry-after"] == "60"
        for address in ("192.0.2.2", "192.0.2.3"):
            assert client.request(method, path, headers={"X-Real-IP": address}).status_code == 200
        # Shared limits still stop a third otherwise eligible client.
        assert client.request(method, path, headers={"X-Real-IP": "192.0.2.4"}).status_code == 429
        now[0] = 60
        assert client.request(method, path, headers={"X-Real-IP": "192.0.2.1"}).status_code == 200


@pytest.mark.parametrize(
    "emails",
    [
        [" A@Example.COM ", "Alice <a@example.com>", "Bob <a@example.com>"],
        ["caf\u00e9@example.com", "cafe\u0301@example.com", "Other <caf\u00e9@example.com>"],
        ["a@xn--bcher-kva.de", "A@b\u00fccher.de", "Other <a@b\u00fccher.de>"],
        ["a@example.com", "x" * 260 + " <a@example.com>", "a@example.com"],
    ],
)
@pytest.mark.parametrize("encoding", ["utf-8", "utf-16", "utf-32"])
def test_login_account_quota_survives_ip_rotation_and_normalizes_email(emails, encoding):
    async def scenario():
        identities = []

        async def downstream(scope, receive, send):
            data = LoginRequest.model_validate(json.loads((await receive())["body"]))
            identities.append(str(data.email))
            await send({"type": "http.response.start", "status": 401, "headers": []})
            await send({"type": "http.response.body", "body": b""})

        guard = APISafeguards(
            downstream,
            settings=Settings(
                _env_file=None,
                railway_environment_id="test",
                login_account_rate_limit=2,
            ),
            limiter=FixedWindowLimiter(60),
        )
        now = [0.0]
        guard.account_limiter.clock = lambda: now[0]
        for n, email in enumerate([*emails, emails[0]]):
            if n == 3:
                now[0] = 900
            sent = []

            async def receive(email=email):
                return {
                    "type": "http.request",
                    "body": json.dumps({"email": email, "password": "synthetic"}).encode(encoding),
                }

            async def send(message, output=sent):
                output.append(message)

            await guard(
                {
                    "type": "http",
                    "path": "/api/v1/auth/login",
                    "method": "POST",
                    "headers": [(b"x-real-ip", f"192.0.2.{n}".encode())],
                },
                receive,
                send,
            )
            assert sent[0]["status"] == (429 if n == 2 else 401)
            if n == 2:
                assert (b"retry-after", b"900") in sent[0]["headers"]
        assert len(identities) == 3 and len(set(identities)) == 1
        assert all("example" not in key[0] for key in guard.account_limiter.buckets)
        assert guard.active == 0

    asyncio.run(scenario())


def test_login_parser_recursion_returns_client_error(monkeypatch):
    parse = Mock(side_effect=RecursionError)
    monkeypatch.setattr(security, "json", Mock(loads=parse))
    downstream = Mock(side_effect=AssertionError("Login should not reach the route"))
    guard = APISafeguards(
        downstream,
        settings=Settings(_env_file=None),
        limiter=FixedWindowLimiter(60),
    )
    response = TestClient(guard).post("/api/v1/auth/login", json={})
    assert response.status_code == 422
    assert response.json() == {"detail": "Invalid login request"}
    assert not guard.account_limiter.buckets
    assert guard.active == 0


@pytest.mark.parametrize("failure", [False, True])
def test_concurrent_work_is_rejected_without_queue_and_recovers(failure):
    async def scenario():
        entered, release = asyncio.Event(), asyncio.Event()

        async def downstream(scope, receive, send):
            entered.set()
            await release.wait()
            if failure:
                raise RuntimeError("simulated downstream failure")
            await send({"type": "http.response.start", "status": 200, "headers": []})
            await send({"type": "http.response.body", "body": b""})

        guard = APISafeguards(
            downstream,
            settings=Settings(
                _env_file=None,
                max_concurrent_recommendations=1,
            ),
            limiter=FixedWindowLimiter(60),
        )
        scope = {"type": "http", "method": "POST", "path": "/api/v1/recommendations", "headers": []}

        async def receive():
            return {"type": "http.request", "body": b"{}"}

        first_messages, rejected = [], []

        async def first_send(message):
            first_messages.append(message)

        async def second_send(message):
            rejected.append(message)

        task = asyncio.create_task(guard(scope, receive, first_send))
        await entered.wait()
        await guard(scope, receive, second_send)
        assert rejected[0]["status"] == 503
        assert (b"retry-after", b"1") in rejected[0]["headers"]
        assert guard.active == 1
        release.set()
        if failure:
            with pytest.raises(RuntimeError):
                await task
        else:
            await task
            await guard(scope, receive, first_send)
        assert guard.active == 0

    asyncio.run(scenario())


def test_slow_drip_body_uses_one_deadline_and_releases_slot():
    async def scenario():
        called, sent = [], []

        async def downstream(*args):
            called.append(True)

        async def receive():
            await asyncio.sleep(0.03)
            return {"type": "http.request", "body": b"x", "more_body": True}

        async def send(message):
            sent.append(message)

        guard = APISafeguards(
            downstream,
            settings=Settings(
                _env_file=None,
                request_body_timeout_seconds=0.08,
            ),
            limiter=FixedWindowLimiter(60),
        )
        await guard(
            {"type": "http", "method": "POST", "path": "/other", "headers": []}, receive, send
        )
        assert sent[0]["status"] == 408 and not called and guard.active == 0

    asyncio.run(scenario())


def test_postgres_transaction_limits_are_api_only_and_parameterized():
    connection = Mock()
    connection.dialect.name = "postgresql"
    api_transaction_limits(Mock(info={}), None, connection)
    connection.execute.assert_not_called()
    api_transaction_limits(Mock(info={"api_request": True}), None, connection)
    connection.execute.assert_called_once()
    query, bindings = connection.execute.call_args.args
    assert str(query).count("set_config(") == 3
    assert bindings == {
        "statement_name": "statement_timeout",
        "statement_value": "8000ms",
        "lock_name": "lock_timeout",
        "lock_value": "2000ms",
        "idle_name": "idle_in_transaction_session_timeout",
        "idle_value": "15000ms",
    }
