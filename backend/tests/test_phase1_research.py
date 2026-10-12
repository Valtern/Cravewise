"""Manual truth vectors and reproducibility independent of live data."""

import copy
import json
from datetime import UTC, datetime
from decimal import Decimal
from unittest.mock import patch

import pytest
from test_recommendations import meal, requirement

from app.schemas.constraints import MealSearchConstraints
from app.services.recommendations import evaluate_recipe
from research.phase1.oracle import Oracle
from research.phase1.run import actual
from research.phase1.scenarios import build
from research.phase1.snapshot import ROOT, candidates, load


def vector(quantity="1.001", price="11", *, optional=False, tags=()):
    data = {
        "captured_at": "2026-10-12T00:00:00+00:00",
        "ingredients": [
            {
                "ingredient": {"id": 1, "normalized_name": "rice"},
                "prices": [
                    {
                        "price": {
                            "id": 1,
                            "currency": "TWD",
                            "unit": "g",
                            "quantity": "1",
                            "estimated_price": price,
                            "observed_at": "2026-10-12T00:00:00+00:00",
                        },
                        "daily": None,
                        "observation": None,
                    }
                ],
            }
        ],
        "recipes": [
            {
                "recipe": {"id": 1, "name": "Vector", "is_active": True},
                "import": None,
                "tags": [{"name": t} for t in tags],
                "lines": [
                    {
                        "ingredient_id": 1,
                        "unit": "g",
                        "quantity": quantity,
                        "source_measure": None,
                        "is_optional": optional,
                    }
                ],
            }
        ],
    }
    return data


@pytest.mark.parametrize(
    "quantity,price,expected",
    [("1", "11", 11), ("1.001", "11", 12), ("1", "11.99", 12), ("1", "0", 0)],
)
def test_manual_whole_twd_truth_vectors(quantity, price, expected):
    data = vector(quantity, price)
    result = Oracle(data).run({"budget": expected})[0]
    assert result[0]["cost"] == expected
    recipe = meal([requirement(quantity=quantity, reference_quantity="1", price=price)])
    assert (
        evaluate_recipe(recipe, MealSearchConstraints(budget=expected)).estimated_additional_cost
        == expected
    )
    if expected:
        assert Oracle(data).run({"budget": expected - 1})[0] == []
        assert evaluate_recipe(recipe, MealSearchConstraints(budget=expected - 1)) is None


def test_manual_identity_optional_and_declared_safety_vectors():
    data = vector(tags=["contains-egg"])
    assert Oracle(data).run({"budget": None, "restrictions": ["egg"]})[0] == []
    assert Oracle(data).run({"budget": None, "excluded_ingredients": ["rice"]})[0] == []
    assert (
        Oracle(data).run(
            {"budget": None, "cook_now": True, "available_ingredients": ["rice flour"]}
        )[0]
        == []
    )
    assert (
        Oracle(data).run({"budget": 0, "cook_now": True, "available_ingredients": ["rice"]})[0][0][
            "cost"
        ]
        == 0
    )
    optional = vector(optional=True)
    assert Oracle(optional).run({"budget": 0, "cook_now": True})[0][0]["cost"] == 0
    assert Oracle(optional).run({"budget": 0, "excluded_ingredients": ["rice"]})[0] == []


def test_pinned_inputs_and_independent_expectations():
    data, checksum = load()
    assert checksum == "022232be8421b3ad19ae1d2d3ba91316bad0bab02b6c4ab2450d0d4c0025155e"
    dataset = json.loads((ROOT / "scenarios.json").read_text(encoding="utf-8"))
    assert build(data) == dataset
    expected = json.loads((ROOT / "expected.json").read_text(encoding="utf-8"))
    oracle = Oracle(data)
    for scenario in dataset["cases"]:
        assert oracle.run(scenario)[0] == expected[scenario["id"]]
    assert len(dataset["cases"]) == 104


def test_oracle_detects_deliberate_production_ceiling_mutation():
    data, _ = load()
    s = {"budget": 100, "available_ingredients": [], "recipe_scope": "meals"}
    capture = datetime.fromisoformat(data["captured_at"])

    class Frozen(datetime):
        @classmethod
        def now(cls, tz=UTC):
            return capture.astimezone(tz)

    from app.core.pricing import purchase_cost

    def wrong_ceiling(*args):
        exact, rounded = purchase_cost(*args)
        return exact, max(Decimal(0), rounded - 1)

    catalog = candidates(data)
    with patch("app.services.recommendations.datetime", Frozen):
        expected = Oracle(data).run(s)[0]
        assert actual(catalog, s) == expected
        with patch("app.services.recommendations.purchase_cost", wrong_ceiling):
            assert actual(catalog, s) != expected
        assert actual(catalog, s) == expected


def test_corrupt_quantity_binding_fails_closed_in_reference():
    data, _ = load()
    row = next(r for r in data["recipes"] if r["recipe"]["name"] == "Green Bean and Rice Casserole")
    line = next(item for item in row["lines"] if Oracle(data).name(item) == "onion")
    assert Oracle(data).quantity(row, line)
    corrupt = copy.deepcopy(row)
    corrupt["import"]["data"]["quantity_estimates"]["onion"]["binding"]["unit"] = "piece"
    assert Oracle(data).quantity(corrupt, line) is None
