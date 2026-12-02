from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool
from test_recommendations import OBSERVED_AT, meal, requirement

from app.core.database import Base, get_session
from app.core.settings import Settings
from app.main import create_app
from app.models import ImportedRecipe, IngredientPrice, Recipe
from app.schemas.constraints import MealSearchConstraints
from app.services import incomplete_costs, recommendations, search
from app.services.recommendations import recommend_from_candidates

STRICT = "/api/v1/recommendations"
BROWSE = f"{STRICT}/incomplete-costs"


def test_browse_only_admits_safe_cost_gaps_and_counts_all_required_lines():
    def unknown():
        item = requirement("basil", price=None)
        item.quantity = None
        return item

    bad_unit = requirement("egg", unit="cup", price=None)
    bad_quantity = requirement("egg", quantity="-1")
    candidates = [
        meal([unknown(), requirement(price="150")], id=1),
        meal([unknown(), requirement(price="151")], id=2),
        meal([unknown(), bad_unit], id=3),
        meal([unknown(), bad_quantity], id=4),
        meal([requirement()], id=5),
        meal([unknown()], id=6, name="Basil meal"),
        meal([unknown(), requirement("peanut oil", optional=True)], id=7),
        meal([unknown()], id=8, tags=["contains-soy"]),
        meal([unknown()], id=9),
        meal([unknown()], id=10),
    ]
    candidates[-2].import_record = ImportedRecipe(
        content_hash="evidence",
        data={
            "quality_review": {
                "policy": "recipe-quality-v1",
                "content_hash": "evidence",
                "category": "side",
            },
        },
    )
    candidates[-1].is_active = False
    constraints = MealSearchConstraints(
        budget=300,
        excluded_ingredients=["peanut oil"],
        restrictions=["soy"],
        craving="creamy noodles",
    )
    strict = recommend_from_candidates(candidates, constraints.model_copy(update={"craving": ""}))
    assert [row.id for row in strict.recommendations] == [5]
    result = incomplete_costs.incomplete_costs_from_candidates(candidates, constraints)
    assert result.confirmed_price_revision == strict.confirmed_price_revision
    assert {row.id: row.known_subtotal for row in result.recipes} == {
        1: Decimal(300),
        6: None,
    }
    assert all(
        row.estimated_additional_cost is None and row.craving is None for row in result.recipes
    )
    assert (
        incomplete_costs.incomplete_costs_from_candidates(reversed(candidates), constraints)
        == result
    )

    pantry = constraints.model_copy(update={"available_ingredients": ["basil"]})
    assert (
        incomplete_costs.incomplete_costs_from_candidates(candidates, pantry).total_unresolved == 0
    )
    # Presence does not excuse an unusable unit or a nonpositive amount.
    pantry = constraints.model_copy(update={"available_ingredients": ["egg"]})
    assert incomplete_costs.incomplete_costs_from_candidates(candidates, pantry) == result


def test_browse_uses_serving_restriction_holds_and_stable_pantry_order():
    recipes = [
        meal([requirement("cooking oil", price=None)], id=1, name="Oil dish"),
        meal([requirement("basil", price=None)], id=2, name="A dish"),
        meal([requirement("basil", price=None), requirement()], id=3, name="Z dish"),
    ]
    with_pantry = MealSearchConstraints(
        budget=300, excluded_ingredients=["peanut oil"], available_ingredients=["rice"]
    )
    # An unresolved cooking oil holds the recipe when peanut oil is excluded.
    recipes[0].import_record = ImportedRecipe(
        content_hash="evidence",
        data={
            "quality_review": {
                "policy": "recipe-quality-v1",
                "content_hash": "evidence",
                "category": "main",
            },
            "phase1_safety": {
                "content_hash": "evidence",
                "uncertain_restrictions": ["peanut"],
            },
        },
    )
    first = incomplete_costs.incomplete_costs_from_candidates(
        recipes, with_pantry.model_copy(update={"limit": 1})
    )
    second = incomplete_costs.incomplete_costs_from_candidates(
        recipes, with_pantry.model_copy(update={"limit": 1, "offset": 1})
    )
    assert first.total_unresolved == second.total_unresolved == 2
    assert [row.id for row in first.recipes + second.recipes] == [3, 2]
    assert first.catalog_revision == second.catalog_revision


@pytest.mark.parametrize("budget", [None, 0, -1])
def test_browse_requires_positive_budget(catalog_client, budget):
    assert catalog_client.post(BROWSE, json={"budget": budget}).status_code == 422


@pytest.mark.parametrize(
    ("payload", "guidance"),
    [
        ({"craving": "花生過敏"}, "restriction_guidance"),
        ({"craving": "is it safe to eat this?"}, "food_safety_guidance"),
        ({"cook_now": True}, None),
    ],
)
def test_guarded_browse_returns_no_rows(catalog_client, payload, guidance):
    response = catalog_client.post(BROWSE, json={"budget": 300, **payload})
    assert response.status_code == 200
    assert response.json()["guidance"] == guidance
    assert response.json()["total_unresolved"] == 0
    assert response.json()["recipes"] == []
    assert response.json()["confirmed_price_revision"] is None
    assert response.headers["cache-control"] == "no-store"


def test_browse_and_strict_share_throttling(catalog_client):
    guarded_app = create_app(
        Settings(_env_file=None, database_url=None, recommendation_rate_limit=1)
    )
    guarded_app.dependency_overrides.update(catalog_client.app.dependency_overrides)
    with TestClient(guarded_app) as client:
        browse = client.post(BROWSE, json={"budget": 300})
        assert browse.status_code == 200
        assert browse.headers["cache-control"] == "no-store"
        strict = client.post(STRICT, json={"budget": 300})
        assert strict.status_code == 429
        assert int(strict.headers["retry-after"]) > 0


def test_browse_api_serializes_partial_cost_separately(catalog_client, monkeypatch):
    records = [
        meal([requirement(), requirement("basil", price=None)], id=11),
        meal([requirement("dill", price=None)], id=12),
        meal([requirement("onion")], id=13, name="A dish"),
        meal([requirement("pepper")], id=14, name="Z dish"),
    ]

    def list_for_serving(_session, *, scope, serving):
        assert scope == "main"
        assert serving is True
        return records

    monkeypatch.setattr(incomplete_costs, "list_recipe_candidates", list_for_serving)
    monkeypatch.setattr(search, "list_recipe_candidates", list_for_serving)

    def rank(feasible, _documents, craving, **_kwargs):
        return (list(reversed(feasible)), "semantic") if craving else (feasible, "empty")

    monkeypatch.setattr(recommendations, "rank_feasible", rank)
    request = {"budget": 300, "recipe_scope": "main", "limit": 1}
    strict_before = catalog_client.post(STRICT, json=request).json()
    first = catalog_client.post(BROWSE, json=request).json()
    second = catalog_client.post(BROWSE, json={**request, "offset": 1}).json()

    assert first["total_unresolved"] == second["total_unresolved"] == 2
    assert first["catalog_revision"] == second["catalog_revision"]
    revision = strict_before["confirmed_price_revision"]
    assert len(revision) == 64
    assert first["confirmed_price_revision"] == second["confirmed_price_revision"] == revision
    assert [row["id"] for row in first["recipes"] + second["recipes"]] == [12, 11]
    assert first["recipes"][0]["known_subtotal"] is None
    assert Decimal(second["recipes"][0]["known_subtotal"]) == 24
    assert second["recipes"][0]["estimated_additional_cost"] is None
    assert second["recipes"][0]["craving"] is None
    assert strict_before["recommendations"][0]["id"] == 13
    records.reverse()
    assert catalog_client.post(STRICT, json=request).json() == strict_before
    assert catalog_client.post(BROWSE, json=request).json() == first
    for offset, expected in enumerate([14, 13]):
        craving = {**request, "offset": offset, "craving": "creamy noodles"}
        strict = catalog_client.post(STRICT, json=craving).json()
        browse = catalog_client.post(BROWSE, json=craving).json()
        assert strict["recommendations"][0]["id"] == expected
        assert strict["catalog_revision"] != strict_before["catalog_revision"]
        assert strict["confirmed_price_revision"] == browse["confirmed_price_revision"] == revision


def test_serving_endpoints_verify_price_changes_across_requests():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)

    def session_for_request():
        with Session(engine) as session:
            yield session

    with Session(engine) as session, session.begin():
        session.add(meal([requirement(), requirement("basil", price=None)], id=11))

    app = create_app(Settings(_env_file=None, database_url=None))
    app.dependency_overrides[get_session] = session_for_request
    request = {"budget": 300}
    with TestClient(app) as client:

        def pair():
            strict = client.post(STRICT, json=request)
            browse = client.post(BROWSE, json=request)
            assert strict.status_code == browse.status_code == 200
            strict, browse = strict.json(), browse.json()
            assert strict["confirmed_price_revision"] == browse["confirmed_price_revision"]
            return strict, browse

        strict_before, browse_before = pair()
        assert strict_before["recommendations"] == []
        assert Decimal(browse_before["recipes"][0]["known_subtotal"]) == 24
        with Session(engine) as session, session.begin():
            recipe = session.get(Recipe, 11)
            basil = next(
                line.ingredient for line in recipe.ingredients if line.ingredient.name == "basil"
            )
            basil.prices.append(
                IngredientPrice(
                    id=2,
                    quantity=Decimal(100),
                    unit="g",
                    estimated_price=Decimal(3),
                    currency="TWD",
                    observed_at=OBSERVED_AT,
                )
            )

        strict_promoted, browse_promoted = pair()
        assert strict_promoted["recommendations"][0]["id"] == 11
        assert Decimal(strict_promoted["recommendations"][0]["estimated_additional_cost"]) == 30
        assert browse_promoted["recipes"] == []
        assert (
            strict_promoted["confirmed_price_revision"] != strict_before["confirmed_price_revision"]
        )

        with Session(engine) as session, session.begin():
            session.get(IngredientPrice, 2).source = "new source"
        strict_repriced, _ = pair()
        assert Decimal(strict_repriced["recommendations"][0]["estimated_additional_cost"]) == 30
        assert (
            strict_repriced["confirmed_price_revision"]
            != strict_promoted["confirmed_price_revision"]
        )

        with Session(engine) as session, session.begin():
            session.delete(session.get(IngredientPrice, 2))
        assert pair() == (strict_before, browse_before)
    engine.dispose()
