"""Presentation/search may improve discovery, never canonical pantry semantics."""

import hashlib
import json
from decimal import Decimal
from pathlib import Path

from app.core.ingredient_presentation import ingredient_presentation, presentation_catalog
from app.models import Ingredient, Recipe, RecipeIngredient
from app.schemas.constraints import MealSearchConstraints
from app.services.recommendations import evaluate_recipe
from research.ingredient_experience.audit import associations, load_catalog

BACKEND = Path(__file__).resolve().parents[1]


def test_complete_presentation_keeps_all_frozen_identities_and_qualifiers():
    frozen, digest = load_catalog()
    data = presentation_catalog()
    names = {row["ingredient"]["normalized_name"] for row in frozen["ingredients"]}
    assert len(names) == 926
    assert set(data["ingredients"]) == names
    assert len(data["categories"]) == 12
    for name, metadata in data["ingredients"].items():
        assert metadata["display_name"]
        assert metadata["category"] in data["categories"]
        assert not (set(metadata["aliases"]) & (names - {name}))
        if "unspecified" in name:
            assert "unspecified" in metadata["display_name"]
    report = json.loads(
        (BACKEND / "research/ingredient_experience/transformation.json").read_text(encoding="utf-8")
    )
    assert report["snapshot_sha256"] == digest
    artifact = BACKEND / "app/data/ingredient_presentation.json"
    assert report["artifact_sha256"] == hashlib.sha256(artifact.read_bytes()).hexdigest()


def test_reviewed_native_and_english_search_names_remain_separate_forms():
    assert "감자" in ingredient_presentation("potato")["aliases"]
    assert "じゃがいも" in ingredient_presentation("potato")["aliases"]
    assert "馬鈴薯-本產" in ingredient_presentation("potato")["aliases"]
    assert "scallion" in ingredient_presentation("green onion")["aliases"]
    assert "spring onion" not in ingredient_presentation("green onion")["aliases"]
    assert "dried oregano" not in ingredient_presentation("oregano")["aliases"]
    assert "고추장" in ingredient_presentation("gochujang paste")["aliases"]
    assert ingredient_presentation("joshinko rice flour")["display_name"].startswith(
        "Non-glutinous"
    )
    assert ingredient_presentation("new specialty ingredient")["category"] == "Other ingredients"


def test_advice_does_not_satisfy_cook_now_or_rewrite_cost_requirements():
    recipe = Recipe(id=1, name="Herb dish", instructions="Cook basil.", is_active=True)
    recipe.ingredients = [
        RecipeIngredient(
            ingredient=Ingredient(id=1, name="Basil", normalized_name="basil"),
            quantity=Decimal(2),
            unit="g",
            is_optional=False,
        )
    ]
    advice = ingredient_presentation("basil")["substitution_advice"]
    assert advice[0]["alternative"] == "dried basil"
    assert (
        evaluate_recipe(
            recipe,
            MealSearchConstraints(
                available_ingredients=["dried basil"], cook_now=True, budget=None
            ),
        )
        is None
    )
    result = evaluate_recipe(
        recipe, MealSearchConstraints(available_ingredients=["dried basil"], budget=None)
    )
    assert result is not None
    assert result.covered_ingredients == []
    assert result.missing_ingredients[0].name == "basil"
    assert result.estimated_additional_cost is None


def test_association_support_is_per_recipe_not_per_line_or_quantity():
    frequency, rows = associations([["a", "a", "b"], ["b"], ["c"]])
    assert frequency == {"a": 1, "b": 2, "c": 1}
    assert len(rows) == 1
    assert rows[0]["support"] == 1
    assert rows[0]["jaccard"] == 0.5
