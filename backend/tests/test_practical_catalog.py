"""Pinned source review, append-only activation and complete 300-recipe browsing."""

from copy import deepcopy
from unittest.mock import patch

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from test_real_catalog import real_engine  # noqa: F401

from app.core.ingredients import normalize_name
from app.data.ingestion.mappings import PRACTICAL_CATALOG
from app.data.promote_discovery_catalog import promote_discovery_catalog
from app.data.promote_practical_prices import promote_practical_prices
from app.data.promote_quantity_estimates import promote_quantity_estimates
from app.models import ImportedRecipe, IngredientPrice, Recipe
from app.repositories.recipes import list_recipe_candidates
from app.schemas.constraints import MealSearchConstraints
from app.services.recommendations import evaluate_recipe, recommend_from_candidates


def test_practical_append_prices_quantities_replay_and_all_300_reachable(real_engine):  # noqa: F811
    with Session(real_engine) as db, db.begin():
        promote_discovery_catalog(db, dry_run=False)
        originals = [(r.id, r.name, r.instructions) for r in db.scalars(select(Recipe))]
        source_hashes = {r.id: r.content_hash for r in db.scalars(select(ImportedRecipe))}
        source_quantities = sorted(
            (i.recipe_id, i.ingredient_id, i.quantity, i.unit, i.source_measure)
            for r in list_recipe_candidates(db)
            for i in r.ingredients
        )
        prices_before = db.scalar(select(func.count()).select_from(IngredientPrice))
        dry = promote_discovery_catalog(db, bundle=PRACTICAL_CATALOG)
        assert dry["recipes_added"] == 34 and dry["ingredients_added"] == 31
        assert len(list_recipe_candidates(db)) == 266
        result = promote_discovery_catalog(db, bundle=PRACTICAL_CATALOG, dry_run=False)
        db.flush()
        assert result["recipes_added"] == 34
        assert db.scalar(select(func.count()).select_from(IngredientPrice)) == prices_before
        assert promote_discovery_catalog(db, bundle=PRACTICAL_CATALOG)["recipes_added"] == 0
        assert promote_practical_prices(db)["fallback_dimensions_added"] > 0
        promote_practical_prices(db, dry_run=False)
        assert promote_practical_prices(db, dry_run=False)["fallback_dimensions_added"] == 0
        prices = db.scalar(select(func.count()).select_from(IngredientPrice))
        dry = promote_quantity_estimates(db)
        assert dry["recipes_updated"] > 100
        assert not any(r.data.get("quantity_estimates") for r in db.scalars(select(ImportedRecipe)))
        promote_quantity_estimates(db, dry_run=False)
        db.flush()
        assert promote_quantity_estimates(db, dry_run=False)["recipes_updated"] == 0
        assert db.scalar(select(func.count()).select_from(IngredientPrice)) == prices
        assert [
            (db.get(Recipe, id).id, db.get(Recipe, id).name, db.get(Recipe, id).instructions)
            for id, _, _ in originals
        ] == originals
        assert {
            id: db.get(ImportedRecipe, id).content_hash for id in source_hashes
        } == source_hashes
        assert (
            sorted(
                (i.recipe_id, i.ingredient_id, i.quantity, i.unit, i.source_measure)
                for r in list_recipe_candidates(db)
                if r.id in {id for id, _, _ in originals}
                for i in r.ingredients
            )
            == source_quantities
        )
        with patch("urllib.request.urlopen", side_effect=AssertionError("Customer HTTP forbidden")):
            recipes = list_recipe_candidates(db)
            assert len(recipes) == 300
            pages = [
                recommend_from_candidates(
                    recipes,
                    MealSearchConstraints(budget=None, recipe_scope="all", limit=100, offset=n),
                )
                for n in (0, 100, 200, 300)
            ]
            assert [len(p.recommendations) for p in pages] == [100, 100, 96, 0]
            assert len({r.id for p in pages for r in p.recommendations}) == 296
            assert len({p.catalog_revision for p in pages}) == 1
            assert pages[2] == recommend_from_candidates(
                reversed(recipes),
                MealSearchConstraints(budget=None, recipe_scope="all", limit=100, offset=200),
            )
            for recipe in recipes:
                pantry = [i.ingredient.normalized_name for i in recipe.ingredients]
                covered = evaluate_recipe(
                    recipe, MealSearchConstraints(budget=0, available_ingredients=pantry)
                )
                assert covered is not None, recipe.name
                assert covered.estimated_additional_cost == 0
                for item in recipe.ingredients:
                    assert (
                        evaluate_recipe(
                            recipe,
                            MealSearchConstraints(
                                budget=None, excluded_ingredients=[item.ingredient.normalized_name]
                            ),
                        )
                        is None
                    )
                if any(t.name == "contains-beef" for t in recipe.tags):
                    assert (
                        evaluate_recipe(
                            recipe, MealSearchConstraints(budget=None, restrictions=["beef"])
                        )
                        is None
                    )
            complete = [evaluate_recipe(r, MealSearchConstraints(budget=None)) for r in recipes]
            assert sum(r.estimated_additional_cost is not None for r in complete) > 50
            first_revision = pages[0].catalog_revision
            recipes[0].description = "Changed catalog detail"
            assert (
                recommend_from_candidates(
                    recipes, MealSearchConstraints(budget=None, recipe_scope="all")
                ).catalog_revision
                != first_revision
            )
        db.rollback()


def test_practical_source_integrity_and_exact_forms():
    records = PRACTICAL_CATALOG["recipes"]
    assert len(records) == 34
    assert all(
        i["canonical"] == normalize_name(i["canonical"])
        for r in records
        for i in r["data"]["ingredients"]
    )
    usda = [r["data"] for r in records if r["data"]["source"] == "usda"]
    assert len(usda) == 26
    assert all(len(r["source_document_sha256"]) == 64 for r in usda)
    assert all(
        r["license"]["additional_attribution"]
        for r in usda
        if r["pdf_page"] in {33, 35, 49, 59, 61, 67, 69, 79}
    )
    assert all("No blanket public-domain" in r["license"]["changes"] for r in usda)
    stir = next(r for r in usda if r["pdf_page"] == 75)
    assert {i["canonical"] for i in stir["ingredients"]} >= {"cooked chicken", "cooked rice"}
    soup = next(r for r in usda if r["pdf_page"] == 39)
    assert {i["canonical"] for i in soup["ingredients"]} >= {
        "canned corn",
        "cream style canned corn",
    }
    fish = next(r for r in usda if r["pdf_page"] == 67)
    assert any(
        i["canonical"] == "nonstick cooking spray"
        and i["quantity"] is None
        and not i["is_optional"]
        for i in fish["ingredients"]
    )
    chickpea = next(r["data"] for r in records if r["data"]["external_id"] == "442280")
    assert "batterGradually" not in chickpea["instructions"]
    assert "batterPour" not in chickpea["instructions"]


def test_corrupt_quantity_generation_aborts_before_any_mutation(real_engine, monkeypatch):  # noqa: F811
    with Session(real_engine) as db:
        originals = {r.id: deepcopy(r.data) for r in db.scalars(select(ImportedRecipe))}
        import app.data.promote_quantity_estimates as module

        monkeypatch.setattr(module, "build_quantity_estimate", lambda item: {"policy": "corrupt"})
        with pytest.raises(ValueError, match="validation"):
            promote_quantity_estimates(db, dry_run=False)
        assert {r.id: r.data for r in db.scalars(select(ImportedRecipe))} == originals
