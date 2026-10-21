import asyncio
import json

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import Base
from app.core.security import APISafeguards, FixedWindowLimiter, client_address
from app.core.settings import Settings


def test_rate_limits_scopes_cors_health_and_recovery(catalog_client):
    app = catalog_client.app
    app.state.settings.recommendation_rate_limit = 2
    app.state.settings.read_rate_limit = 3
    now = [100.0]
    app.state.limiter.clock = lambda: now[0]
    origin = {"Origin": "http://localhost:3000"}
    for _ in range(2):
        assert catalog_client.post("/api/v1/recommendations", json={"budget": 0}).status_code == 200
    response = catalog_client.post("/api/v1/recommendations", json={}, headers=origin)
    assert response.status_code == 429
    assert response.json() == {"detail": "Too many requests"}
    assert response.headers["retry-after"] == "60"
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["access-control-allow-origin"] == origin["Origin"]
    assert "Retry-After" in response.headers["access-control-expose-headers"]
    # Reads have their own allowance, shared between the two catalog routes.
    assert catalog_client.get("/api/v1/ingredients").status_code == 200
    assert catalog_client.get("/api/v1/recipes").status_code == 200
    assert catalog_client.get("/api/v1/ingredients").status_code == 200
    assert catalog_client.get("/api/v1/recipes").status_code == 429
    for _ in range(4):
        assert catalog_client.get("/health").status_code == 200
        preflight = catalog_client.options(
            "/api/v1/recommendations",
            headers={**origin, "Access-Control-Request-Method": "POST"},
        )
        assert preflight.status_code == 200
    assert catalog_client.get("/docs").status_code == 404
    now[0] += 59.1
    assert catalog_client.post("/api/v1/recommendations", json={}).headers["retry-after"] == "1"
    now[0] += 0.9
    assert catalog_client.post("/api/v1/recommendations", json={"budget": 0}).status_code == 200
    assert catalog_client.get("/api/v1/ingredients").status_code == 200


def test_invalid_requests_count_and_local_headers_cannot_evade_limit(catalog_client):
    catalog_client.app.state.settings.recommendation_rate_limit = 1
    with catalog_client as client:
        assert client.post("/api/v1/recommendations", json={}).status_code == 422
        response = client.post(
            "/api/v1/recommendations",
            json={},
            headers={"X-Real-IP": "8.8.8.8", "X-Forwarded-For": "1.1.1.1"},
        )
        assert response.status_code == 429


def test_railway_clients_have_distinct_allowances(catalog_client):
    catalog_client.app.state.settings.railway_environment_id = "test-railway"
    catalog_client.app.state.settings.recommendation_rate_limit = 1
    with catalog_client as client:
        for ip in ["8.8.8.8", "1.1.1.1"]:
            headers = {"X-Real-IP": ip}
            assert (
                client.post("/api/v1/recommendations", json={}, headers=headers).status_code == 422
            )
            assert (
                client.post("/api/v1/recommendations", json={}, headers=headers).status_code == 429
            )


@pytest.mark.parametrize(
    "headers,railway,expected",
    [
        ([(b"x-real-ip", b"8.8.8.8")], False, "127.0.0.1"),
        ([(b"x-real-ip", b"8.8.8.8")], True, "8.8.8.8"),
        ([(b"x-real-ip", b"2001:0db8::1")], True, "2001:db8::1"),
        ([(b"x-real-ip", b"8.8.8.8, 1.1.1.1")], True, "127.0.0.1"),
        ([(b"x-real-ip", b"invalid")], True, "127.0.0.1"),
        ([(b"x-real-ip", b"\xff")], True, "127.0.0.1"),
        ([(b"x-real-ip", b"8.8.8.8"), (b"x-real-ip", b"1.1.1.1")], True, "127.0.0.1"),
        ([(b"x-forwarded-for", b"8.8.8.8")], True, "127.0.0.1"),
        ([], True, "127.0.0.1"),
    ],
)
def test_client_address_trust_and_validation(headers, railway, expected):
    assert (
        client_address({"headers": headers, "client": ("127.0.0.1", 1234)}, railway=railway)
        == expected
    )


def test_limiter_memory_bound_preserves_active_counters():
    now = [0.0]
    limiter = FixedWindowLimiter(60, clock=lambda: now[0], capacity=2)
    assert limiter.hit(("a", "reads"), 1) == 0
    now[0] = 10
    assert limiter.hit(("b", "reads"), 1) == 0
    assert limiter.hit(("c", "reads"), 1) == 50
    assert limiter.hit(("a", "reads"), 1) == 50
    assert len(limiter.buckets) == 2
    now[0] = 60
    assert limiter.hit(("c", "reads"), 1) == 0
    assert limiter.hit(("b", "reads"), 1) == 10
    limiter.buckets.clear()
    assert limiter.hit(("b", "reads"), 1) == 0


def test_limiting_can_be_disabled(catalog_client):
    app = catalog_client.app
    app.state.settings.rate_limit_enabled = False
    app.state.settings.recommendation_rate_limit = 1
    with catalog_client as client:
        for _ in range(3):
            assert client.post("/api/v1/recommendations", json={}).status_code == 422
    assert not app.state.limiter.buckets


def test_body_limit_safe_error_and_cors(catalog_client):
    response = catalog_client.post(
        "/api/v1/recommendations",
        content=b" " * 65537,
        headers={"Content-Type": "application/json", "Origin": "http://localhost:3000"},
    )
    assert response.status_code == 413
    assert response.json() == {"detail": "Request body too large"}
    assert response.headers["access-control-allow-origin"] == "http://localhost:3000"
    assert response.headers["x-content-type-options"] == "nosniff"


@pytest.mark.parametrize("chunks,accepted", [([b"abc", b"de"], True), ([b"abc", b"def"], False)])
def test_body_limit_counts_chunks_without_content_length(chunks, accepted):
    received, sent = [], []

    async def downstream(_scope, receive, send):
        received.append(await receive())
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b"ok"})

    messages = iter(
        {"type": "http.request", "body": chunk, "more_body": i < len(chunks) - 1}
        for i, chunk in enumerate(chunks)
    )

    async def receive():
        return next(messages)

    async def send(message):
        sent.append(message)

    middleware = APISafeguards(
        downstream,
        settings=Settings(_env_file=None, max_request_body_bytes=5),
        limiter=FixedWindowLimiter(60),
    )
    scope = {"type": "http", "method": "POST", "path": "/other", "headers": []}
    asyncio.run(middleware(scope, receive, send))
    assert sent[0]["status"] == (200 if accepted else 413)
    if accepted:
        assert received == [{"type": "http.request", "body": b"abcde", "more_body": False}]
    else:
        assert not received


def catalog_snapshot(engine):
    with Session(engine) as session:
        return {
            table.name: session.execute(select(table).order_by(*table.primary_key)).all()
            for table in Base.metadata.sorted_tables
        }


@pytest.mark.parametrize("field", ["available_ingredients", "excluded_ingredients"])
@pytest.mark.parametrize(
    "literal", ["rice'; DROP TABLE recipes; --", '" OR 1=1 --', "<script>alert(1)</script>"]
)
def test_hostile_looking_names_are_unknown_literals_and_do_not_mutate(
    catalog_client, seeded_engine, field, literal
):
    before = catalog_snapshot(seeded_engine)
    payload = {"budget": 100000, "restrictions": ["vegan"], "limit": 100}
    expected = catalog_client.post("/api/v1/recommendations", json=payload).json()
    response = catalog_client.post("/api/v1/recommendations", json={**payload, field: [literal]})
    assert response.status_code == 200
    assert response.json() == expected
    assert expected["total_feasible"] == 32
    assert all("vegan" in meal["tags"] for meal in expected["recommendations"])
    assert catalog_snapshot(seeded_engine) == before


@pytest.mark.parametrize(
    "invalid",
    [
        {"available_ingredients": ["rice"] * 201},
        {"excluded_ingredients": ["egg"] * 201},
        {"restrictions": ["vegan"] * 21},
        {"available_ingredients": ["x" * 121]},
        {"excluded_ingredients": ["x" * 121]},
        {"available_ingredients": [f"ingredient {i}" for i in range(201)]},
    ],
)
def test_raw_and_normalized_input_bounds(catalog_client, invalid):
    assert (
        catalog_client.post("/api/v1/recommendations", json={"budget": 100, **invalid}).status_code
        == 422
    )


def test_large_legitimate_bounded_request_still_works(catalog_client):
    names = [f"{i:03d}" + "x" * 117 for i in range(200)]
    payload = {"budget": 0, "available_ingredients": names, "excluded_ingredients": names}
    assert len(json.dumps(payload).encode()) < 65536
    response = catalog_client.post("/api/v1/recommendations", json=payload)
    assert response.status_code == 200
    assert response.json()["recommendations"] == []
