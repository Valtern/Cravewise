from sqlalchemy.orm import Session
from test_recommendations import meal, requirement

from app.models import ImportedRecipe
from app.repositories.recipes import catalog_distribution
from app.schemas.constraints import MealSearchConstraints
from app.services.recommendations import recommend_from_candidates


def test_exclusion_counts_explain_each_hidden_recipe_once_without_relaxing_constraints():
    unknown = requirement()
    unknown.quantity, unknown.source_measure = None, "a handful"
    recipes = [
        meal([requirement()], id=1),
        meal([requirement()], id=2, tags=["contains-egg"]),
        meal([unknown], id=3),
        meal([requirement(price=None)], id=4),
        meal([requirement(price="200")], id=5),
    ]
    result = recommend_from_candidates(
        recipes, MealSearchConstraints(budget=100, restrictions=["egg"], limit=1)
    )
    assert result.discovery.catalog_total == result.discovery.category_total == 5
    assert result.discovery.excluded == {
        "restrictions_or_exclusions": 1,
        "unknown_quantity": 1,
        "unpriced": 1,
        "over_budget": 1,
    }
    assert result.total_feasible == 1
    assert [r.id for r in result.recommendations] == [1]
    unlimited = recommend_from_candidates(
        recipes, MealSearchConstraints(budget=None, restrictions=["egg"])
    )
    assert unlimited.total_feasible == 4
    assert unlimited.discovery.excluded == {"restrictions_or_exclusions": 1}


def test_cook_now_counts_only_missing_required_pantry_items():
    recipes = [meal([requirement()], id=1), meal([requirement("egg")], id=2)]
    result = recommend_from_candidates(
        recipes, MealSearchConstraints(budget=0, cook_now=True, available_ingredients=["rice"])
    )
    assert result.discovery.excluded == {"cook_now": 1}
    assert result.total_feasible == 1


def test_invalid_inactive_and_withheld_records_do_not_inflate_catalog(seeded_engine):
    with Session(seeded_engine) as db, db.begin():
        recipe = meal([], id=1001)
        recipe.import_record = ImportedRecipe(
            source="manual",
            external_id="count-test",
            source_url="https://example.test/recipe",
            content_hash="a" * 64,
            data={
                "quality_review": {
                    "policy": "recipe-quality-v1",
                    "content_hash": "a" * 64,
                    "category": "invalid",
                }
            },
        )
        from datetime import UTC, datetime

        recipe.import_record.fetched_at = datetime.now(UTC)
        db.add(recipe)
        db.flush()
        counts = catalog_distribution(db)
        assert counts["unreviewed"] == 1
        assert None not in counts and "invalid" not in counts
        inactive = meal([requirement()], id=2000)
        inactive.is_active = False
        result = recommend_from_candidates([inactive], MealSearchConstraints(budget=None))
        assert result.discovery.catalog_total == result.discovery.category_total == 0
        db.rollback()
