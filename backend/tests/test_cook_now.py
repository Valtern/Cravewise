from decimal import Decimal

import pytest
from pydantic import ValidationError
from test_recommendations import meal, requirement

from app.core.ingredient_relationships import related_forms
from app.schemas.constraints import MealSearchConstraints
from app.services.recommendations import evaluate_recipe


@pytest.mark.parametrize("budget", [None, 0, 100])
def test_cook_now_requires_exact_required_identities_in_every_budget(budget):
    recipe = meal(
        [
            requirement("canned tomato"),
            requirement("water", price="0"),
            requirement("salt", optional=True),
        ]
    )
    exact = ["canned tomato", "water"]
    assert (
        evaluate_recipe(
            recipe, MealSearchConstraints(budget=budget, cook_now=True, available_ingredients=exact)
        ).estimated_additional_cost
        == 0
    )
    for pantry in [[], ["tomato", "water"], ["canned tomato"]]:
        assert (
            evaluate_recipe(
                recipe,
                MealSearchConstraints(budget=budget, cook_now=True, available_ingredients=pantry),
            )
            is None
        )
    assert (
        evaluate_recipe(
            recipe, MealSearchConstraints(budget=0, available_ingredients=["canned tomato"])
        )
        is not None
    )


def test_optional_exclusions_and_restrictions_still_apply_to_cook_now():
    recipe = meal([requirement("rice"), requirement("egg", optional=True)], tags=["contains-egg"])
    for rules in [{"restrictions": ["egg"]}, {"excluded_ingredients": ["egg"]}]:
        assert (
            evaluate_recipe(
                recipe,
                MealSearchConstraints(
                    budget=None, cook_now=True, available_ingredients=["rice"], **rules
                ),
            )
            is None
        )


def test_unknown_amount_of_selected_identity_does_not_require_purchase():
    item = requirement()
    item.quantity, item.source_measure = None, "a handful"
    result = evaluate_recipe(
        meal([item]), MealSearchConstraints(budget=0, cook_now=True, available_ingredients=["rice"])
    )
    assert result.estimated_additional_cost == Decimal(0)
    assert result.covered_ingredients[0].quantity is None


def test_relationships_are_advisory_symmetric_and_composition_conservative():
    assert related_forms("garlic") == ["garlic powder"]
    assert related_forms("garlic powder") == ["garlic"]
    assert related_forms("garlic salt") == []
    assert "canned tomato" in related_forms("tomato")
    assert related_forms("unknown") == []
    related_forms("garlic").clear()
    assert related_forms("garlic") == ["garlic powder"]


@pytest.mark.parametrize("value", ["true", 1, None])
def test_cook_now_boolean_contract_is_strict(value):
    with pytest.raises(ValidationError):
        MealSearchConstraints(budget=0, cook_now=value)
