from decimal import Decimal, localcontext
from fractions import Fraction
from unittest.mock import patch

import pytest

from app.core.pricing import purchase_cost
from app.schemas.constraints import MealSearchConstraints
from app.services.recommendations import evaluate_recipe
from tests.test_recommendations import meal, requirement


@pytest.mark.parametrize(
    "amount,expected",
    [
        ("11.00", "11"),
        ("11.01", "12"),
        ("11.15", "12"),
        ("11.99", "12"),
        ("12.00", "12"),
        ("0", "0"),
        ("0.00001", "1"),
    ],
)
def test_mathematical_ceiling_preserves_unrounded_evidence(amount, expected):
    unrounded, cost = purchase_cost(Decimal(1), Decimal(amount), Decimal(1))
    assert unrounded == Decimal(amount)
    assert cost == Decimal(expected) and cost.as_tuple().exponent == 0


def test_division_boundary_does_not_depend_on_process_decimal_precision():
    # Numeric(12, 3)/(12, 2) DB operands, with a repeating quotient just above an integer.
    quantities = (Decimal("999999999.999"), Decimal("9999999999.99"), Decimal("999999999.998"))
    with localcontext() as context:
        context.prec = 6
        unrounded, cost = purchase_cost(*quantities)
    exact = Fraction(quantities[0]) * Fraction(quantities[1]) / Fraction(quantities[2])
    assert cost == Decimal(exact.__ceil__())
    assert unrounded > quantities[1]


def test_each_line_is_ceiled_before_total_and_budget_filter_without_http():
    recipe = meal(
        [
            requirement("rice", "1", "g", "1", "10.51"),
            requirement("cooking oil", "1", "ml", "1", "7.04"),
            requirement("egg", "1", "piece", "1", "5.00"),
        ]
    )
    with patch("urllib.request.urlopen", side_effect=AssertionError("Customer HTTP forbidden")):
        assert evaluate_recipe(recipe, MealSearchConstraints(budget="23.99")) is None
        result = evaluate_recipe(recipe, MealSearchConstraints(budget=24))
        assert result == evaluate_recipe(recipe, MealSearchConstraints(budget=24))
    assert result.estimated_additional_cost == Decimal(24)
    assert sum(i.estimated_cost for i in result.missing_ingredients) == Decimal(24)
    assert {i.name: i.estimated_cost for i in result.missing_ingredients} == {
        "rice": Decimal(11),
        "cooking oil": Decimal(8),
        "egg": Decimal(5),
    }
    exact = sum(i.pricing.unrounded_line_cost for i in result.missing_ingredients)
    assert exact == Decimal("22.55")
    assert all(
        i.pricing.line_rounding_policy == "whole-twd-line-ceiling-v1"
        for i in result.missing_ingredients
    )
    assert {i.name: i.pricing.reference_price for i in result.missing_ingredients}[
        "rice"
    ] == Decimal("10.51")
    body = result.model_dump(mode="json")
    assert body["estimated_additional_cost"] == "24"
    assert all("." not in i["estimated_cost"] for i in body["missing_ingredients"])


@pytest.mark.parametrize(
    "values",
    [("0", "1", "1"), ("1", "-1", "1"), ("1", "1", "0"), ("NaN", "1", "1"), ("1", "Infinity", "1")],
)
def test_invalid_cost_operands_fail_closed(values):
    with pytest.raises(ValueError):
        purchase_cost(*(Decimal(v) for v in values))
