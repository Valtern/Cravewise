"""Offline pinned promotion and full-catalog retrieval under the real safety gate."""

from unittest.mock import patch

import pytest
from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from test_real_catalog import real_engine  # noqa: F401

from app.data.ingestion.mappings import DISCOVERY_CATALOG
from app.data.promote_discovery_catalog import promote_discovery_catalog
from app.models import ImportedRecipe, Ingredient, IngredientPrice, Recipe
from app.repositories.recipes import list_recipe_candidates
from app.schemas.constraints import MealSearchConstraints
from app.services.recommendations import evaluate_recipe, recommend_from_candidates


def test_append_replay_and_all_pages_preserve_safety_and_existing_data(real_engine):  # noqa: F811
    with Session(real_engine) as db, db.begin():
        originals = [(r.id, r.name, r.instructions) for r in db.scalars(select(Recipe))]
        prices = db.scalar(select(func.count()).select_from(IngredientPrice))
        assert promote_discovery_catalog(db)["recipes_added"] == 54
        assert db.scalar(select(func.count()).select_from(Ingredient)) == 263
        result = promote_discovery_catalog(db, dry_run=False)
        assert result["recipes_added"] == 54 and result["ingredients_added"] == 13
        db.flush()
        replay = promote_discovery_catalog(db, dry_run=False)
        assert replay["recipes_added"] == replay["ingredients_added"] == 0
        assert db.scalar(select(func.count()).select_from(IngredientPrice)) == prices
        assert [
            (db.get(Recipe, id).id, db.get(Recipe, id).name, db.get(Recipe, id).instructions)
            for id, _, _ in originals
        ] == originals
        with patch("urllib.request.urlopen", side_effect=AssertionError("Customer HTTP forbidden")):
            candidates = list_recipe_candidates(db)
            assert len(candidates) == 266
            pages = [
                recommend_from_candidates(
                    candidates,
                    MealSearchConstraints(budget=None, recipe_scope="all", limit=100, offset=n),
                )
                for n in (0, 100, 200, 300)
            ]
            assert [len(p.recommendations) for p in pages] == [100, 100, 62, 0]
            ids = [r.id for p in pages for r in p.recommendations]
            assert len(ids) == len(set(ids)) == 262
            assert pages[1] == recommend_from_candidates(
                reversed(candidates),
                MealSearchConstraints(budget=None, recipe_scope="all", limit=100, offset=100),
            )
            for recipe in candidates:
                all_foods = [i.ingredient.normalized_name for i in recipe.ingredients]
                assert (
                    evaluate_recipe(
                        recipe, MealSearchConstraints(budget=0, available_ingredients=all_foods)
                    ).estimated_additional_cost
                    == 0
                )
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
                if any(
                    i.quantity is None
                    and not i.is_optional
                    and i.ingredient.normalized_name != "water"
                    for i in recipe.ingredients
                ):
                    assert evaluate_recipe(recipe, MealSearchConstraints(budget=1000000)) is None
            shirazi = next(r for r in candidates if r.name == "Salad Shirazi")
            assert (
                evaluate_recipe(
                    shirazi, MealSearchConstraints(budget=None)
                ).estimated_additional_cost
                is None
            )
            omelet = next(r for r in candidates if r.name == "Baked Brunch Omelet")
            assert (
                evaluate_recipe(omelet, MealSearchConstraints(budget=None, restrictions=["egg"]))
                is None
            )
            assert (
                evaluate_recipe(omelet, MealSearchConstraints(budget=None, restrictions=["vegan"]))
                is None
            )
        # Keep the shared module fixture unchanged for its original regression tests.
        db.rollback()


def test_changed_pinned_review_blocks_without_target_mutation(real_engine, monkeypatch):  # noqa: F811
    with Session(real_engine) as db:
        count = db.scalar(select(func.count()).select_from(ImportedRecipe))
        monkeypatch.setitem(
            DISCOVERY_CATALOG["recipes"][0]["data"], "instructions", "Changed source"
        )
        with pytest.raises(ValueError, match="hash"):
            promote_discovery_catalog(db, dry_run=False)
        assert db.scalar(select(func.count()).select_from(ImportedRecipe)) == count


@pytest.mark.parametrize("offset", [-1, True, "100", 1.5, 100001])
def test_invalid_page_offset_rejected(offset):
    with pytest.raises(ValidationError):
        MealSearchConstraints(budget=None, offset=offset)
