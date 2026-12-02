from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from app.core.settings import Settings
from app.data.seed_catalog import load_catalog
from app.main import create_app


def test_explicit_no_limit_is_deterministic_and_omission_remains_invalid(catalog_client):
    payload = {"budget": None, "limit": 100}
    first = catalog_client.post("/api/v1/recommendations", json=payload)
    assert first.status_code == 200
    assert first.json()["total_feasible"] == 100
    assert catalog_client.post("/api/v1/recommendations", json=payload).json() == first.json()
    assert catalog_client.post("/api/v1/recommendations", json={}).status_code == 422


def test_valid_api_response_contains_partitioned_requirements_and_exact_cost(catalog_client):
    payload = {"budget": "100", "available_ingredients": ["rice", "egg", "onion"], "limit": 100}
    response = catalog_client.post("/api/v1/recommendations", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["currency"] == "TWD"
    assert data["total_feasible"] == len(data["recommendations"]) > 0
    assert catalog_client.post("/api/v1/recommendations", json=payload).json() == data
    for meal in data["recommendations"]:
        assert {
            "id",
            "name",
            "description",
            "prep_minutes",
            "servings",
            "cuisine",
            "instructions",
            "tags",
        } <= meal.keys()
        covered = {item["name"] for item in meal["covered_ingredients"]}
        missing = {item["name"] for item in meal["missing_ingredients"]}
        assert covered <= set(payload["available_ingredients"])
        assert not missing & set(payload["available_ingredients"])
        assert not covered & missing
        assert Decimal(meal["estimated_additional_cost"]) == sum(
            (Decimal(item["estimated_cost"]) for item in meal["missing_ingredients"]), Decimal(0)
        )
        assert Decimal(meal["estimated_additional_cost"]) <= Decimal(payload["budget"])
        assert all(Decimal(item["quantity"]) > 0 for item in meal["missing_ingredients"])
    rice_meal = next(
        item for item in data["recommendations"] if item["name"] == "Ginger chicken rice"
    )
    # 220 g thigh (25/100 g), 12 g ginger (14/100 g), 15 ml sauce (10/100 ml),
    # 10 ml oil (10/100 ml), and free water; rice is already in the pantry.
    assert rice_meal["estimated_additional_cost"] == "60"
    assert {q["name"]: q["estimated_cost"] for q in rice_meal["missing_ingredients"]} == {
        "chicken thigh": "55",
        "ginger": "2",
        "soy sauce": "2",
        "cooking oil": "1",
        "water": "0",
    }


def test_api_exposes_exact_stored_fixture_instructions(catalog_client):
    stored = {recipe.name: recipe.instructions for recipe in load_catalog().recipes}
    response = catalog_client.post("/api/v1/recommendations", json={"budget": 1000, "limit": 100})
    assert response.status_code == 200
    meals = response.json()["recommendations"]
    assert len(meals) == 100
    assert all(item["instructions"] == stored[item["name"]] for item in meals)


@pytest.mark.parametrize(
    "restriction,blocked",
    [
        ("pork", {"contains-pork"}),
        ("seafood", {"contains-seafood"}),
        ("peanut", {"contains-peanut"}),
        ("dairy", {"contains-dairy"}),
        ("egg", {"contains-egg"}),
        ("soy", {"contains-soy"}),
        ("gluten", {"contains-gluten"}),
        ("vegetarian", {"contains-pork", "contains-beef", "contains-chicken", "contains-seafood"}),
        (
            "vegan",
            {
                "contains-pork",
                "contains-beef",
                "contains-chicken",
                "contains-seafood",
                "contains-dairy",
                "contains-egg",
            },
        ),
    ],
)
def test_api_restrictions_against_actual_fixture(catalog_client, restriction, blocked):
    response = catalog_client.post(
        "/api/v1/recommendations",
        json={"budget": 100000, "restrictions": [restriction], "limit": 100},
    )
    assert response.status_code == 200
    data = response.json()
    expected = {
        item.name
        for item in load_catalog().recipes
        if not set(item.tags) & blocked
        and (restriction not in {"vegan", "vegetarian"} or restriction in item.tags)
    }
    assert {item["name"] for item in data["recommendations"]} == expected
    assert data["total_feasible"] == len(expected)
    assert all(not set(item["tags"]) & blocked for item in data["recommendations"])


def test_api_exact_exclusion_and_legacy_category_exclusion(catalog_client):
    data = catalog_client.post(
        "/api/v1/recommendations",
        json={"budget": 100000, "excluded_ingredients": ["  ONION  ", "pork"], "limit": 100},
    ).json()
    assert data["total_feasible"] > 0
    for item in data["recommendations"]:
        names = {q["name"] for q in item["missing_ingredients"] + item["covered_ingredients"]}
        assert "onion" not in names
        assert "contains-pork" not in item["tags"]


def test_api_enforces_exact_development_price_budget_boundary(catalog_client):
    payload = {"available_ingredients": ["rice"], "limit": 100}
    at_boundary = catalog_client.post(
        "/api/v1/recommendations", json={**payload, "budget": "60"}
    ).json()
    below_boundary = catalog_client.post(
        "/api/v1/recommendations", json={**payload, "budget": "59.99"}
    ).json()
    assert "Ginger chicken rice" in {meal["name"] for meal in at_boundary["recommendations"]}
    assert "Ginger chicken rice" not in {meal["name"] for meal in below_boundary["recommendations"]}


def test_zero_budget_empty_and_full_pantry(catalog_client):
    empty = catalog_client.post("/api/v1/recommendations", json={"budget": 0})
    assert empty.status_code == 200
    assert empty.json() == {
        "requested_search_mode": "ordinary",
        "applied_search_mode": "ordinary",
        "experimental_status": "not_requested",
        "experimental_fallback_reason": None,
        "craving_status": "empty",
        "craving_answerability": None,
        "currency": "TWD",
        "total_feasible": 0,
        "recommendations": [],
        "catalog_revision": "4f53cda18c2baa0c0354bb5f9a3ecbe5ed12ab4d8e11ba873c2f11161202b945",
        "confirmed_price_revision": None,
        "discovery": {
            "catalog_total": 100,
            "categories": {"main": 100},
            "category_total": 100,
            "excluded": {"over_budget": 100},
        },
    }
    pantry = [item.name for item in load_catalog().ingredients]
    full = catalog_client.post(
        "/api/v1/recommendations",
        json={"budget": 0, "available_ingredients": pantry, "limit": 100},
    )
    assert full.status_code == 200
    assert full.json()["total_feasible"] == len(full.json()["recommendations"]) == 100
    assert all(item["estimated_additional_cost"] == "0" for item in full.json()["recommendations"])
    assert all(item["missing_ingredients"] == [] for item in full.json()["recommendations"])


@pytest.mark.parametrize(
    "invalid",
    [
        {"currency": "USD"},
        {"budget": -1},
        {"budget": "NaN"},
        {"budget": "1.001"},
        {"available_ingredients": [" "]},
        {"available_ingredients": [12]},
        {"available_ingredients": "rice"},
        {"excluded_ingredients": [None]},
        {"restrictions": ["invented-diet"]},
        {"restrictions": "vegan"},
        {"limit": 0},
        {"limit": 101},
        {"limit": 1.5},
        {"limit": True},
        {"unknown_field": "typo"},
    ],
)
def test_invalid_request_is_client_error(catalog_client, invalid):
    response = catalog_client.post("/api/v1/recommendations", json={"budget": 100, **invalid})
    assert response.status_code == 422


def test_budget_required_and_no_result_limit_metadata(catalog_client):
    assert catalog_client.post("/api/v1/recommendations", json={}).status_code == 422
    data = catalog_client.post(
        "/api/v1/recommendations", json={"budget": 100000, "limit": 1}
    ).json()
    assert data["total_feasible"] == 100
    assert len(data["recommendations"]) == 1


@pytest.mark.parametrize("configured", [False, True])
def test_database_failure_returns_safe_503(tmp_path, configured):
    url = f"sqlite+pysqlite:///{(tmp_path / 'missing-directory/catalog.db').as_posix()}"
    app = create_app(Settings(_env_file=None, database_url=url if configured else None))
    response = TestClient(app).post("/api/v1/recommendations", json={"budget": 100})
    assert response.status_code == 503
    expected = "Database unavailable" if configured else "Database is not configured"
    assert response.json() == {"detail": expected}
