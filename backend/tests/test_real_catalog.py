"""Actual pinned cookbook selection through transactional activation and the normal API."""

from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, func, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.core.database import Base, get_session
from app.core.settings import Settings
from app.data.ingestion.mappings import REAL_CATALOG
from app.data.promote_real_catalog import promote_real_catalog
from app.data.promote_reviewed_catalog import promote_reviewed_catalog
from app.data.seed_catalog import SOURCE, load_catalog, seed_catalog
from app.main import create_app
from app.models import ImportedRecipe, Ingredient, Recipe
from app.repositories.recipes import list_recipe_candidates
from app.schemas.constraints import MealSearchConstraints
from app.services.recommendations import evaluate_recipe


@pytest.fixture(scope="module")
def real_engine():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    with Session(engine) as db, db.begin():
        seed_catalog(db, load_catalog())
        promote_reviewed_catalog(db, dry_run=False)
        before = db.scalar(select(func.count()).select_from(Ingredient))
        result = promote_real_catalog(db)
        assert result["recipes_added"] == 210
        assert result["synthetic_recipes_retired"] == 100
        assert before == db.scalar(select(func.count()).select_from(Ingredient)) == 93
        promote_real_catalog(db, dry_run=False)
    yield engine
    engine.dispose()


def test_retained_fixtures_atomic_activation_and_idempotency(real_engine):
    with Session(real_engine) as db, db.begin():
        result = promote_real_catalog(db, dry_run=False)
        assert all(
            result[k] == 0
            for k in (
                "ingredients_added",
                "recipes_added",
                "synthetic_prices_added",
                "synthetic_recipes_retired",
            )
        )
        assert (
            db.scalar(select(func.count()).select_from(Recipe).where(Recipe.source == SOURCE))
            == 100
        )
        assert (
            db.scalar(select(func.count()).select_from(Recipe).where(Recipe.is_active.is_(True)))
            == 212
        )
        assert db.scalar(select(func.count()).select_from(Ingredient)) == 263
        assert len(load_catalog().recipes) == 100


def test_every_pinned_real_recipe_feasible_with_its_pantry_and_zero_budget(real_engine):
    queries = []

    def query(*args):
        queries.append(args[2])

    event.listen(real_engine, "before_cursor_execute", query)
    try:
        with (
            Session(real_engine) as db,
            patch("urllib.request.urlopen", side_effect=AssertionError("HTTP forbidden")),
        ):
            recipes = list_recipe_candidates(db)
            assert len(recipes) == 212
            assert len(queries) <= 6
            for recipe in recipes:
                pantry = [
                    i.ingredient.normalized_name for i in recipe.ingredients if not i.is_optional
                ]
                result = evaluate_recipe(
                    recipe, MealSearchConstraints(budget=0, available_ingredients=pantry)
                )
                assert result is not None, recipe.name
                assert result.estimated_additional_cost == 0
                assert result.attribution.revision_id
                assert result.attribution.license_url
                assert not result.missing_ingredients
                if any(
                    i.quantity is None
                    and not i.is_optional
                    and i.ingredient.normalized_name != "water"
                    for i in recipe.ingredients
                ):
                    assert evaluate_recipe(recipe, MealSearchConstraints(budget=1000000)) is None
    finally:
        event.remove(real_engine, "before_cursor_execute", query)


def test_real_api_budget_restrictions_exclusions_order_and_source_gaps(real_engine):
    app = create_app(Settings(_env_file=None, database_url=None))

    def sessions():
        with Session(real_engine) as db:
            yield db

    app.dependency_overrides[get_session] = sessions
    with (
        TestClient(app) as client,
        patch("urllib.request.urlopen", side_effect=AssertionError("HTTP forbidden")),
    ):
        assert len(client.get("/api/v1/ingredients").json()) == 263
        body = {
            "recipe_scope": "all",
            "budget": "0",
            "available_ingredients": ["potato", "butter"],
            "limit": 100,
        }
        first = client.post("/api/v1/recommendations", json=body)
        assert first.status_code == 200
        assert first.json() == client.post("/api/v1/recommendations", json=body).json()
        names = [r["name"] for r in first.json()["recommendations"]]
        assert "Potatoes Anna" in names
        assert all(r["attribution"] for r in first.json()["recommendations"])
        for restriction in ("dairy", "vegan"):
            result = client.post(
                "/api/v1/recommendations", json=body | {"restrictions": [restriction]}
            ).json()
            assert "Potatoes Anna" not in [r["name"] for r in result["recommendations"]]
        excluded = client.post(
            "/api/v1/recommendations", json=body | {"excluded_ingredients": ["potato"]}
        ).json()
        assert not any(r["name"] == "Potatoes Anna" for r in excluded["recommendations"])
        for budget in ("1", "100", "1000"):
            response = client.post("/api/v1/recommendations", json={"budget": budget, "limit": 100})
            assert response.status_code == 200
            assert len(response.json()["recommendations"]) <= 100
            assert all(
                float(r["estimated_additional_cost"]) <= float(budget)
                for r in response.json()["recommendations"]
            )
        source_only = client.post(
            "/api/v1/recommendations",
            json={
                "budget": "0",
                "available_ingredients": ["sugar", "water"],
                "recipe_scope": "component",
                "restrictions": ["vegan"],
            },
        ).json()
        assert source_only["recommendations"]
        assert all("vegan" in r["tags"] for r in source_only["recommendations"])
        assert any(
            i["quantity"] is None and i["source_measure"]
            for r in source_only["recommendations"]
            for i in r["covered_ingredients"]
        )
        assert any(
            r["servings"] is None or r["prep_minutes"] is None
            for r in source_only["recommendations"]
        )


def test_changed_review_blocks_before_any_new_mutation(real_engine):
    with Session(real_engine) as db, db.begin():
        row = db.scalar(
            select(ImportedRecipe).where(
                ImportedRecipe.external_id == REAL_CATALOG["recipes"][0]["data"]["external_id"]
            )
        )
        original = row.data
        row.data = row.data | {"curation": original["curation"] | {"servings": 999}}
        db.flush()
        with pytest.raises(ValueError, match="review differs"):
            promote_real_catalog(db, dry_run=False)
        row.data = original


def test_pinned_audit_and_source_inventory_are_complete():
    audit = REAL_CATALOG["audit"]
    assert audit["considered"] == 3798
    assert (
        audit["considered"] == audit["promoted_total_including_pr22"] + audit["quarantined_total"]
    )
    assert (
        audit["source_aliases_accepted"] + audit["source_aliases_quarantined"]
        == audit["source_aliases_considered"]
    )
    assert (
        audit["new_ingredients_from_recipes"] + audit["new_ingredients_official_only"]
        == audit["new_ingredients"]
    )
    assert all(i["source_evidence"] for i in REAL_CATALOG["new_ingredients"])
    bun = next(r for r in REAL_CATALOG["recipes"] if r["data"]["name"] == "Hot Cross Bun")
    assert "12 buns" in bun["data"]["preparation_note"]
    assert "2.5 hours" in bun["data"]["preparation_note"]
    assert bun["review"]["prep_minutes"] is None
    cake = next(i for i in bun["data"]["ingredients"] if "cake fresh yeast" in i["original"])
    assert cake["canonical"] == "fresh yeast" and cake["quantity"] is None
    for record in REAL_CATALOG["recipes"]:
        assert "{{" not in record["data"].get("preparation_note", "")
        assert "<br" not in record["data"].get("preparation_note", "")
    pancake = next(r for r in REAL_CATALOG["recipes"] if r["data"]["name"] == "Almond Pancakes")
    assert "8 ea. 4 in pancakes" in pancake["data"]["preparation_note"]
    assert "{{convert|4|in|cm|adj=on}}" in pancake["data"]["source_summary"]["yield"]
