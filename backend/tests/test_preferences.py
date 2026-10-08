from uuid import uuid4

import pytest
from sqlalchemy.orm import Session

from app.models.accounts import CustomerPreference

PATH = "/api/v1/auth/preferences"
DEFAULT = {"pantry": [], "budget": 100, "restrictions": []}


def test_no_limit_preferences_round_trip_and_numeric_preferences_still_work(catalog_client):
    _, headers = account(catalog_client)
    for budget in [300, None, 0, 1000]:
        desired = {**DEFAULT, "budget": budget}
        assert catalog_client.put(PATH, headers=headers, json=desired).status_code == 200
        assert catalog_client.get(PATH, headers=headers).json() == desired


def account(client):
    response = client.post(
        "/api/v1/auth/register",
        json={"name": "Alex", "email": f"{uuid4()}@example.com", "password": "a useful passphrase"},
    )
    assert response.status_code == 201
    data = response.json()
    return data, {"Authorization": f"Bearer {data['access_token']}"}


def test_preferences_restore_after_logout_and_new_session(catalog_client):
    tokens, headers = account(catalog_client)
    assert catalog_client.get(PATH, headers=headers).json() == DEFAULT
    desired = {"pantry": ["rice", "egg"], "budget": 300, "restrictions": ["pork"]}
    saved = catalog_client.put(PATH, headers=headers, json=desired)
    assert saved.status_code == 200
    assert saved.headers["cache-control"] == "no-store"
    catalog_client.post("/api/v1/auth/logout", json={"refresh_token": tokens["refresh_token"]})
    assert catalog_client.get(PATH, headers=headers).status_code == 401
    new_session = catalog_client.post(
        "/api/v1/auth/login",
        json={"email": tokens["customer"]["email"], "password": "a useful passphrase"},
    ).json()
    restored = catalog_client.get(
        PATH, headers={"Authorization": f"Bearer {new_session['access_token']}"}
    )
    assert restored.json() == {**desired, "pantry": ["egg", "rice"]}


def test_preferences_are_account_bound_and_cannot_accept_customer_id(catalog_client):
    _, first = account(catalog_client)
    _, second = account(catalog_client)
    catalog_client.put(PATH, headers=first, json={**DEFAULT, "budget": 0})
    assert catalog_client.get(PATH, headers=second).json() == DEFAULT
    assert (
        catalog_client.put(PATH, headers=second, json={**DEFAULT, "customer_id": 1}).status_code
        == 422
    )


@pytest.mark.parametrize("method", ["get", "put"])
def test_preferences_require_auth(catalog_client, method):
    kwargs = {"json": DEFAULT} if method == "put" else {}
    assert getattr(catalog_client, method)(PATH, **kwargs).status_code == 401


def test_preference_reads_and_writes_share_existing_session_rate_limit(catalog_client):
    _, headers = account(catalog_client)
    catalog_client.app.state.settings.auth_session_rate_limit = 2
    assert catalog_client.get(PATH, headers=headers).status_code == 200
    assert catalog_client.put(PATH, headers=headers, json=DEFAULT).status_code == 200
    response = catalog_client.get(PATH, headers=headers)
    assert response.status_code == 429
    assert "retry-after" in response.headers
    assert response.headers["cache-control"] == "no-store"


@pytest.mark.parametrize(
    "invalid",
    [
        {"budget": -1},
        {"budget": 1001},
        {"budget": True},
        {"budget": 1.5},
        {"pantry": ["invented"]},
        {"pantry": [4]},
        {"pantry": ["rice"] * 201},
        {"restrictions": ["shellfish"]},
        {"restrictions": ["pork"] * 21},
    ],
)
def test_invalid_preferences_do_not_replace_saved_values(catalog_client, invalid):
    _, headers = account(catalog_client)
    assert catalog_client.put(PATH, headers=headers, json={**DEFAULT, **invalid}).status_code == 422
    assert catalog_client.get(PATH, headers=headers).json() == DEFAULT


def test_pantry_names_normalize_deduplicate_and_sort(catalog_client):
    _, headers = account(catalog_client)
    response = catalog_client.put(
        PATH, headers=headers, json={**DEFAULT, "pantry": [" Rice ", "egg", "rice"]}
    )
    assert response.json()["pantry"] == ["egg", "rice"]


def test_malformed_storage_fails_safely(catalog_client, seeded_engine):
    tokens, headers = account(catalog_client)
    with Session(seeded_engine) as db:
        db.add(
            CustomerPreference(
                customer_id=tokens["customer"]["id"],
                pantry={"wrong": "shape"},
                budget=100,
                restrictions=["uncontrolled"],
            )
        )
        db.commit()
    assert catalog_client.get(PATH, headers=headers).json() == DEFAULT
