import copy
import json
import re
from pathlib import Path
from unittest.mock import patch

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from test_real_catalog import real_engine  # noqa: F401

from app.core.recipe_quality import in_recipe_scope, recipe_quality
from app.data.ingestion.mappings import PRACTICAL_CATALOG
from app.data.ingestion.parsers import digest
from app.data.promote_discovery_catalog import promote_discovery_catalog
from app.data.promote_quantity_estimates import promote_quantity_estimates
from app.data.recipe_quality import promote_quality, review_for, reviewed_catalog
from app.models import ImportedRecipe, IngredientPrice, Recipe
from app.repositories.recipes import list_recipe_candidates
from app.schemas.constraints import MealSearchConstraints
from app.services.recommendations import recommend_from_candidates, recommend_meals

PROFESSIONAL = json.loads(
    (Path(__file__).parents[1] / "app/data/professional_catalog.json").read_text("utf-8")
)


def test_complete_catalog_review_promotion_scopes_safety_and_replay(real_engine):  # noqa: F811
    with Session(real_engine) as db, db.begin():
        promote_discovery_catalog(db, dry_run=False)
        promote_discovery_catalog(db, bundle=PRACTICAL_CATALOG, dry_run=False)
        original = [(r.id, r.instructions) for r in db.scalars(select(Recipe))]
        hashes = {r.id: r.content_hash for r in db.scalars(select(ImportedRecipe))}
        prices = db.scalar(select(func.count()).select_from(IngredientPrice))
        assert promote_quality(db)["meal_suitable"] == 88
        assert promote_discovery_catalog(db, bundle=PROFESSIONAL)["recipes_added"] == 7
        promote_discovery_catalog(db, bundle=PROFESSIONAL, dry_run=False)
        promote_quality(db, dry_run=False)
        assert promote_quality(db, dry_run=False)["reviews_updated"] == 0
        assert promote_discovery_catalog(db, bundle=PROFESSIONAL)["recipes_added"] == 0
        promote_quantity_estimates(db, dry_run=False)
        db.flush()
        assert {id: db.get(ImportedRecipe, id).content_hash for id in hashes} == hashes
        assert [(id, db.get(Recipe, id).instructions) for id, _ in original] == original
        assert db.scalar(select(func.count()).select_from(IngredientPrice)) == prices
        with patch("urllib.request.urlopen", side_effect=AssertionError("Customer HTTP forbidden")):
            meals = recommend_meals(db, MealSearchConstraints(budget=None, limit=100))
            assert meals.total_feasible == 95
            assert meals.discovery.catalog_total == 303
            assert meals.discovery.category_total == 95
            assert meals.discovery.categories == {
                "main": 67,
                "breakfast": 28,
                "component": 69,
                "side": 60,
                "dessert": 53,
                "beverage": 13,
                "snack": 13,
            }
            assert meals.discovery.excluded == {}
            assert all(r.recipe_kind in {"main", "breakfast"} for r in meals.recommendations)
            assert meals == recommend_meals(db, MealSearchConstraints(budget=None, limit=100))
            assert len(list_recipe_candidates(db, scope="meals")) == 95
            all_recipes = list_recipe_candidates(db)
            all_result = recommend_from_candidates(
                all_recipes, MealSearchConstraints(budget=None, recipe_scope="all", limit=100)
            )
            assert all_result.total_feasible == 303
            preparations = recommend_meals(
                db, MealSearchConstraints(budget=None, recipe_scope="component", limit=100)
            )
            assert preparations.total_feasible == 69
            assert preparations.discovery.catalog_total == 303
            assert preparations.discovery.category_total == 69
            assert "Cornstarch Slurry" in {r.name for r in preparations.recommendations}
            for scope in ["meals", "all", "component", "dessert", "beverage"]:
                result = recommend_meals(
                    db,
                    MealSearchConstraints(
                        budget=None, recipe_scope=scope, excluded_ingredients=["egg"]
                    ),
                )
                assert all(
                    "egg" not in {i.name for i in r.covered_ingredients + r.missing_ingredients}
                    for r in result.recommendations
                )
            for budget in [0, 100, 300]:
                result = recommend_meals(db, MealSearchConstraints(budget=budget, limit=100))
                assert all(r.estimated_additional_cost <= budget for r in result.recommendations)
            recipe = next(r for r in all_recipes if r.name == "Grilled Cheese Sandwich II")
            pantry = [i.ingredient.normalized_name for i in recipe.ingredients]
            assert (
                recommend_from_candidates(
                    [recipe], MealSearchConstraints(budget=0, available_ingredients=pantry)
                ).total_feasible
                == 1
            )
            row = recipe.import_record
            row.data = {
                **row.data,
                "quality_review": {**row.data["quality_review"], "content_hash": "corrupt"},
            }
            assert recipe_quality(recipe) is None and not in_recipe_scope(recipe, "meals")
        db.rollback()


def test_pinned_review_rejects_changed_source_and_duplicate_free_inventory():
    reviews = reviewed_catalog()
    # Historical manifest is preserved; expansion reviews are additive.
    asian = json.loads(
        (Path(__file__).parents[1] / "app/data/asian_quality_reviews.json").read_text("utf-8")
    )["decisions"]
    everyday_keys = {("manual", f"everyday-{number:02}") for number in range(1, 21)}
    assert everyday_keys <= reviews.keys()
    assert len(reviews) == 307 + 395 + len(asian) + len(everyday_keys)
    assert len({(r["source"], r["external_id"]) for r in asian}) == len(asian)
    row = copy.deepcopy(PROFESSIONAL["recipes"][0]["data"])
    row["content_hash"] = "corrupt"
    with pytest.raises(ValueError, match="differs"):
        review_for(row)
    for recipe in PROFESSIONAL["recipes"]:
        data = recipe["data"]
        assert (
            digest({k: v for k, v in data.items() if k != "content_hash"}) == data["content_hash"]
        )
        assert not data["license"]["images_copied"]
        assert data["instructions"].startswith("1 ")
        assert "yield:" not in data["instructions"]
        assert recipe["review"]["rights_reviewed"]
        raw = data["original_page_text"]
        method = raw[re.search(r"\n1\s+(?:Heat|Preheat|Slice|In|Place)\b", raw).start() :]
        if len(data["pdf_pages"]) == 2:
            method = (
                method.split("continued on page")[0]
                + method[re.search(r"\n4 Meanwhile", method).start() :]
            )
        method = method.split("yield:")[0]
        method = re.sub(r"\nmain dishes[^\n]*\s*$", "", method)
        assert " ".join(data["instructions"].split()) == " ".join(method.split())
