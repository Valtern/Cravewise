"""Frozen household evidence, fail-closed models and hard-budget integration."""

from copy import deepcopy
from datetime import UTC, datetime
from decimal import Decimal

import pytest

from app.core import quantity_estimates
from app.core.quantity_estimates import checksum, usable_quantity_estimate
from app.data.quantity_model import build_quantity_estimate
from app.models import ImportedRecipe, Ingredient, IngredientPrice, Recipe, RecipeIngredient
from app.schemas.constraints import MealSearchConstraints
from app.services.incomplete_costs import incomplete_costs_from_candidates
from app.services.recommendations import evaluate_recipe, recommend_from_candidates


def modeled_item(name="plain flour", measure="1 cup all-purpose flour", *, quantity=None):
    ingredient = Ingredient(name=name, normalized_name=name)
    ingredient.prices = [
        IngredientPrice(
            id=1,
            quantity=Decimal(1000),
            unit="g",
            estimated_price=Decimal(75),
            currency="TWD",
            observed_at=datetime(2026, 10, 1, tzinfo=UTC),
        )
    ]
    item = RecipeIngredient(
        ingredient=ingredient,
        quantity=Decimal(quantity) if quantity else None,
        unit="g",
        source_measure=measure,
        is_optional=False,
    )
    recipe = Recipe(
        id=1,
        name="Test meal",
        servings=2,
        prep_minutes=20,
        instructions="Cook the ingredients.",
        ingredients=[item],
        tags=[],
    )
    recipe.import_record = ImportedRecipe(
        source="wikibooks",
        external_id="frozen-household",
        source_url="https://example.org",
        content_hash="a" * 64,
        fetched_at=datetime.now(UTC),
        data={
            "ingredients": [
                {"canonical": name, "quantity": quantity, "unit": "g", "source_measure": measure}
            ],
            "curation": {},
        },
    )
    return item


def freeze(item):
    payload = build_quantity_estimate(item)
    item.recipe.import_record.data |= {
        "quantity_estimates": {item.ingredient.normalized_name: payload}
    }
    return payload


def test_package_total_net_mass_is_not_multiplied_by_can_count():
    payload = freeze(modeled_item("canned corn", "2 cans (about 30 ounces) corn"))
    assert payload["quantity"] == "978.059"
    assert payload["parts"][0]["method"] == "authored_package_total_mass"
    assert usable_quantity_estimate(modeled_item("canned corn", "Cans of corn")) is None


def test_shared_source_amount_is_not_assigned_to_each_component():
    item = modeled_item(measure="1 cup plain flour and cornstarch")
    item.recipe.import_record.data["ingredients"][0] |= {
        "shared_source_row": True,
        "quantity_requires_manual_review": True,
    }
    assert build_quantity_estimate(item) is None
    assert evaluate_recipe(item.recipe, MealSearchConstraints(budget=1000)) is None
    result = evaluate_recipe(item.recipe, MealSearchConstraints(budget=None))
    assert result.missing_ingredients[0].cost_unavailable_reason == "unknown_quantity"


def test_known_modeled_quantity_without_price_is_reported_as_unpriced():
    item = modeled_item()
    payload = freeze(item)
    item.ingredient.prices = []
    result = evaluate_recipe(item.recipe, MealSearchConstraints(budget=None))
    line = result.missing_ingredients[0]
    assert line.cost_unavailable_reason == "unpriced"
    assert line.quantity_estimate == payload
    assert line.quantity is None
    assert evaluate_recipe(item.recipe, MealSearchConstraints(budget=1000)) is None


def test_storage_decimal_padding_does_not_invalidate_or_change_binding():
    item = modeled_item("onion", "1 medium onion", quantity="1")
    item.unit = "piece"
    item.recipe.import_record.data["ingredients"][0]["unit"] = "piece"
    payload = freeze(item)
    item.quantity = Decimal("1.000")
    assert usable_quantity_estimate(item) == payload
    assert build_quantity_estimate(item) == payload


def test_declared_produce_size_is_preserved_and_fresh_herb_is_not_dried():
    item = modeled_item("onion", "1 medium onion", quantity="1")
    item.unit = "piece"
    item.recipe.import_record.data["ingredients"][0]["unit"] = "piece"
    payload = freeze(item)
    assert "medium" in payload["parts"][0]["portion_modifier"]
    assert build_quantity_estimate(modeled_item("oregano", "1 cup fresh oregano")) is None


@pytest.mark.parametrize(
    "measure, grams",
    [
        ("1 cup all-purpose flour", "149.740"),
        ("1½ cups all-purpose flour", "224.610"),
        ("⅓ cup all-purpose flour", "49.914"),
        ("1–2 cups all-purpose flour", "299.480"),
        ("12 oz all-purpose flour", "340.195"),
    ],
)
def test_published_household_portion_and_standard_mass(measure, grams):
    item = modeled_item(measure=measure)
    original = deepcopy(item.recipe.import_record.data)
    payload = freeze(item)
    assert Decimal(payload["quantity"]) == Decimal(grams)
    assert usable_quantity_estimate(item) == payload
    assert item.quantity is None and item.source_measure == measure
    assert original["ingredients"] == item.recipe.import_record.data["ingredients"]
    assert item.recipe.import_record.content_hash == "a" * 64


@pytest.mark.parametrize(
    "change", ["checksum", "quantity", "measure", "source", "servings", "bad_namespace"]
)
def test_stale_or_corrupt_payload_fails_closed(change):
    item = modeled_item()
    payload = freeze(item)
    if change == "checksum":
        payload["checksum"] = "b" * 64
    if change == "quantity":
        payload["quantity"] = "0"
    if change == "measure":
        item.source_measure = "2 cups all-purpose flour"
    if change == "source":
        item.recipe.import_record.content_hash = "b" * 64
    if change == "servings":
        item.recipe.servings = 8
    if change == "bad_namespace":
        item.recipe.import_record.data["quantity_estimates"] = []
    assert usable_quantity_estimate(item) is None
    assert evaluate_recipe(item.recipe, MealSearchConstraints(budget=1000)) is None
    assert (
        evaluate_recipe(item.recipe, MealSearchConstraints(budget=None)).estimated_additional_cost
        is None
    )


def test_recomputed_checksum_cannot_hide_broken_arithmetic():
    item = modeled_item()
    payload = freeze(item)
    payload["quantity"] = "1"
    payload["checksum"] = checksum({k: v for k, v in payload.items() if k != "checksum"})
    assert usable_quantity_estimate(item) is None


def test_recipe_binding_is_shared_within_evaluation_and_rebuilt_after_edit(monkeypatch):
    first = modeled_item()
    second = modeled_item("canned corn", "2 cans (about 30 ounces) corn")
    recipe = first.recipe
    recipe.import_record.data["ingredients"] += second.recipe.import_record.data["ingredients"]
    recipe.ingredients.append(second)
    recipe.import_record.data["quantity_estimates"] = {
        item.ingredient.normalized_name: build_quantity_estimate(item) for item in (first, second)
    }
    recipe_hashes = []

    def record(payload):
        if "instructions" in payload:
            recipe_hashes.append(payload["instructions"])
        return checksum(payload)

    monkeypatch.setattr(quantity_estimates, "checksum", record)
    request = MealSearchConstraints(budget=1000, recipe_scope="all")
    before = recommend_from_candidates([recipe], request)
    assert before.recommendations[0].estimated_additional_cost == 86
    assert recipe_hashes == [recipe.instructions]
    recipe.instructions += " Serve warm."
    after = recommend_from_candidates([recipe], request)
    assert after.total_feasible == 0
    assert after.confirmed_price_revision != before.confirmed_price_revision


def test_incomplete_costs_reuses_validated_estimate_within_one_request(monkeypatch):
    priced = modeled_item("canned corn", "2 cans (about 30 ounces) corn")
    payload = freeze(priced)
    gap = modeled_item("zucchini", "Some zucchini")
    priced.recipe.ingredients.append(gap)
    checked = []

    def record(body):
        if body.get("policy") == quantity_estimates.POLICY:
            checked.append(body)
        return checksum(body)

    monkeypatch.setattr(quantity_estimates, "checksum", record)
    request = MealSearchConstraints(budget=1000, recipe_scope="all")
    before = incomplete_costs_from_candidates([priced.recipe], request)
    assert before.recipes[0].known_subtotal == 74
    assert len(checked) == 1

    payload["checksum"] = "bad"
    after = incomplete_costs_from_candidates([priced.recipe], request)
    assert after.recipes[0].known_subtotal is None
    assert len(checked) == 2


@pytest.mark.parametrize(
    "name,measure",
    [
        ("cooking oil", "Oil for deep frying"),
        ("plain flour", "4 milk cups all-purpose flour"),
        ("parsley", "1 bunch parsley"),
        ("onion", "1 handful onions"),
        ("parmesan cheese", "1 cup hard Parmesan"),
    ],
)
def test_unbounded_or_incompatible_measures_are_not_invented(name, measure):
    assert build_quantity_estimate(modeled_item(name, measure)) is None


def test_merged_known_and_unknown_lines_must_all_be_supported():
    item = modeled_item()
    item.recipe.import_record.data["ingredients"].append(
        {
            "canonical": "plain flour",
            "quantity": None,
            "unit": "g",
            "source_measure": "extra flour as needed",
        }
    )
    assert build_quantity_estimate(item) is None


def test_seasoning_is_explicit_economic_assumption_not_preservation_salinity():
    item = modeled_item("salt", "Salt to taste")
    payload = freeze(item)
    assert payload["quantity"] == "4.600"
    assert payload["parts"][0]["method"] == "seasoning_allowance"
    assert payload["parts"][0]["donor_count"] == 20
    item.recipe.instructions = "Prepare a brine to preserve the vegetables."
    assert build_quantity_estimate(item) is None


def test_approximate_cost_uses_same_whole_twd_lines_for_filtering_and_display():
    item = modeled_item()
    freeze(item)
    recipe = item.recipe
    result = evaluate_recipe(recipe, MealSearchConstraints(budget=12))
    assert result.cost_is_approximate
    line = result.missing_ingredients[0]
    assert line.quantity is None and line.source_measure == item.source_measure
    assert line.quantity_estimate["quantity"] == "149.740"
    assert line.pricing.unrounded_line_cost == Decimal("11.2305")
    assert line.estimated_cost == result.estimated_additional_cost == 12
    assert evaluate_recipe(recipe, MealSearchConstraints(budget=11)) is None
    assert evaluate_recipe(recipe, MealSearchConstraints(budget=0)) is None
    assert evaluate_recipe(
        recipe, MealSearchConstraints(budget=0, available_ingredients=["plain flour"])
    )
    assert (
        evaluate_recipe(
            recipe, MealSearchConstraints(budget=None, excluded_ingredients=["plain flour"])
        )
        is None
    )
    constraints = MealSearchConstraints(budget=1000)
    assert recommend_from_candidates([recipe], constraints) == recommend_from_candidates(
        [recipe], constraints
    )


def test_authored_known_quantity_stays_preferred_over_household_proxy():
    item = modeled_item(quantity="125")
    assert build_quantity_estimate(item) is None
    result = evaluate_recipe(item.recipe, MealSearchConstraints(budget=1000))
    assert result.missing_ingredients[0].quantity == 125
    assert result.missing_ingredients[0].quantity_estimate is None


def test_zero_reference_water_does_not_fabricate_quantity_or_make_other_unknowns_free():
    item = modeled_item("water", "Water as needed")
    item.ingredient.prices[0].estimated_price = Decimal(0)
    result = evaluate_recipe(item.recipe, MealSearchConstraints(budget=0))
    assert result.estimated_additional_cost == 0
    assert result.missing_ingredients[0].quantity is None
    assert result.missing_ingredients[0].pricing.quantity_independent_zero
    item.ingredient.normalized_name = "plain flour"
    assert evaluate_recipe(item.recipe, MealSearchConstraints(budget=0)) is None
