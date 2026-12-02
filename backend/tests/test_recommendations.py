from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import event
from sqlalchemy.orm import Session

from app.models import Ingredient, IngredientPrice, Recipe, RecipeIngredient, RecipeTag
from app.schemas.constraints import MealSearchConstraints
from app.services.recommendations import (
    evaluate_recipe,
    recommend_from_candidates,
    recommend_meals,
)

OBSERVED_AT = datetime(2026, 9, 30, tzinfo=UTC)


def test_historical_mixed_case_identity_matches_exclusions_and_pantry():
    recipe = meal([requirement(name="Guizhou-style sausage", price=None)])
    excluded = MealSearchConstraints(budget=None, excluded_ingredients=["Guizhou-style sausage"])
    assert evaluate_recipe(recipe, excluded) is None
    pantry = MealSearchConstraints(
        budget=0, cook_now=True, available_ingredients=["Guizhou-style sausage"]
    )
    result = evaluate_recipe(recipe, pantry)
    assert result is not None and result.estimated_additional_cost == 0
    assert [line.name for line in result.covered_ingredients] == ["Guizhou-style sausage"]


def requirement(
    name="rice", quantity="200", unit="g", reference_quantity="100", price="12", optional=False
):
    ingredient = Ingredient(name=name, normalized_name=name)
    if price is not None:
        ingredient.prices = [
            IngredientPrice(
                id=1,
                quantity=Decimal(reference_quantity),
                unit=unit,
                estimated_price=Decimal(price),
                currency="TWD",
                observed_at=OBSERVED_AT,
            )
        ]
    return RecipeIngredient(
        ingredient=ingredient, quantity=Decimal(quantity), unit=unit, is_optional=optional
    )


def meal(items, *, name="Rice meal", id=1, tags=()):
    return Recipe(
        id=id,
        name=name,
        description="Test meal",
        prep_minutes=20,
        servings=2,
        instructions="Cook ingredients.",
        ingredients=items,
        tags=[RecipeTag(name=tag) for tag in tags],
    )


def test_shared_price_selection_is_bounded_and_changes_are_visible_next_request(monkeypatch):
    from app.services import recommendations as service

    first = requirement()
    shared = first.ingredient
    second = requirement()
    second.ingredient = shared
    recipes = [meal([first]), meal([second], name="Another rice meal", id=2)]
    request = MealSearchConstraints(budget=100, recipe_scope="all")
    original = service.reference_price
    calls = []

    def counted(*args, **kwargs):
        calls.append(args[0].ingredient)
        return original(*args, **kwargs)

    monkeypatch.setattr(service, "reference_price", counted)
    before = recommend_from_candidates(recipes, request)
    assert before.total_feasible == 2
    assert len(calls) == 1
    assert {r.estimated_additional_cost for r in before.recommendations} == {Decimal("24")}

    shared.prices[0].estimated_price = Decimal("60")
    after = recommend_from_candidates(recipes, request)
    assert after.total_feasible == 0
    assert len(calls) == 2


def test_shared_price_selection_keeps_unit_and_currency_boundaries():
    grams = requirement()
    pieces = requirement(quantity="2", unit="piece", price=None)
    pieces.ingredient = grams.ingredient
    request = MealSearchConstraints(budget=100, recipe_scope="all")
    response = recommend_from_candidates(
        [meal([grams]), meal([pieces], name="Rice by pieces", id=2)], request
    )
    assert [recipe.id for recipe in response.recommendations] == [1]
    assert response.discovery.excluded == {"unpriced": 1}


@pytest.mark.parametrize("problem", ["quantity", "price", "unit"])
def test_no_limit_preserves_unknown_cost_and_source_measure(problem):
    item = requirement(price=None if problem == "price" else "12")
    if problem == "quantity":
        item.quantity, item.source_measure = None, "a handful"
    if problem == "unit":
        item.unit, item.source_measure = "cup", "1 cup"
    recipe = meal([item])
    assert evaluate_recipe(recipe, MealSearchConstraints(budget=1000)) is None
    result = evaluate_recipe(recipe, MealSearchConstraints(budget=None))
    assert result.estimated_additional_cost is None
    missing = result.missing_ingredients[0]
    assert missing.estimated_cost is None and missing.pricing is None
    assert missing.source_measure == item.source_measure
    assert (
        missing.cost_unavailable_reason
        == {"quantity": "unknown_quantity", "price": "unpriced", "unit": "unsupported_unit"}[
            problem
        ]
    )


def test_unknown_cost_total_is_not_a_partial_sum_or_zero():
    recipe = meal([requirement(), requirement("egg", price=None)])
    result = evaluate_recipe(recipe, MealSearchConstraints(budget=None))
    assert result.estimated_additional_cost is None
    assert [i.estimated_cost for i in result.missing_ingredients] == [None, Decimal(24)]
    assert evaluate_recipe(recipe, MealSearchConstraints(budget=1000)) is None


def test_no_limit_restrictions_exclusions_and_invalid_amounts_stay_hard():
    item = requirement(quantity="0", price=None)
    assert evaluate_recipe(meal([item]), MealSearchConstraints(budget=None)) is None
    item.quantity = None
    item.source_measure = "to taste"
    recipe = meal([item], tags=["contains-egg"])
    assert evaluate_recipe(recipe, MealSearchConstraints(budget=None, restrictions=["egg"])) is None
    assert (
        evaluate_recipe(recipe, MealSearchConstraints(budget=None, restrictions=["vegan"])) is None
    )
    assert (
        evaluate_recipe(recipe, MealSearchConstraints(budget=None, excluded_ingredients=["rice"]))
        is None
    )
    assert evaluate_recipe(recipe, MealSearchConstraints(budget=0, available_ingredients=["rice"]))
    assert evaluate_recipe(recipe, MealSearchConstraints(budget=0)) is None


@pytest.mark.parametrize("budget", [None, 1000])
def test_pantry_coverage_ranks_first_with_stable_ties(budget):
    candidates = [
        meal([requirement("egg", price="1")], name="A cheap meal", id=1),
        meal([requirement(), requirement("egg")], name="Uses rice", id=2),
        meal([requirement()], name="Rice only", id=3),
    ]
    constraints = MealSearchConstraints(budget=budget, available_ingredients=["rice"])
    result = recommend_from_candidates(candidates, constraints)
    assert [r.id for r in result.recommendations] == [3, 2, 1]
    assert recommend_from_candidates(reversed(candidates), constraints) == result


def test_empty_pantry_no_limit_returns_unpriced_recipes_deterministically():
    candidates = [
        meal([requirement(price=None)], name="B", id=2),
        meal([requirement(price=None)], name="A", id=1),
    ]
    result = recommend_from_candidates(candidates, MealSearchConstraints(budget=None))
    assert result.total_feasible == 2
    assert [r.id for r in result.recommendations] == [1, 2]


@pytest.mark.parametrize("budget", [None, 1000])
def test_customer_evaluation_cannot_open_external_connections(seeded_engine, monkeypatch, budget):
    import socket

    def forbidden(*args, **kwargs):
        raise AssertionError("Customer evaluation attempted an external connection")

    monkeypatch.setattr(socket.socket, "connect", forbidden)
    with Session(seeded_engine) as session:
        first = recommend_meals(session, MealSearchConstraints(budget=budget, limit=100))
        assert first.total_feasible == 100
        assert recommend_meals(session, MealSearchConstraints(budget=budget, limit=100)) == first


def test_capability_audit_separates_multiple_blockers_using_same_evaluator():
    from app.data.recommendation_audit import audit_candidates

    item = requirement(price=None)
    item.quantity, item.source_measure = None, "to taste"
    recipes = [meal([item]), meal([requirement()], id=2)]
    report = audit_candidates(recipes)
    assert report["pantry_usable"] == 2
    assert report["empty_pantry_cost_complete"] == 1
    assert report["blocker_combinations"] == {"none": 1, "unknown_quantity+unpriced": 1}
    assert report["setups"]["empty_no_limit"]["total"] == 2
    assert report["setups"]["empty_1000"]["total"] == 1


def test_instructions_preserve_whitespace_without_affecting_evaluation():
    recipe = meal([requirement()], tags=["vegetarian"])
    constraints = MealSearchConstraints(budget=100)
    baseline = evaluate_recipe(recipe, constraints).model_dump(exclude={"instructions"})
    stored = "  Rinse rice.\n\nCook gently; serve.  "
    recipe.instructions = stored
    result = evaluate_recipe(recipe, constraints)
    assert result.instructions == recipe.instructions == stored
    assert result.model_dump(exclude={"instructions"}) == baseline


def test_normalization_and_unknown_pantry_do_not_change_cost():
    constraints = MealSearchConstraints(
        budget=100,
        currency=" twd ",
        available_ingredients=[" RICE ", "Rice", "  unknown   herb "],
        excluded_ingredients=["  GREEN   ONION ", "green onion"],
        restrictions=["  VEGAN ", "vegan"],
    )
    assert constraints.available_ingredients == ["rice", "unknown herb"]
    assert constraints.excluded_ingredients == ["green onion"]
    assert constraints.restrictions == ["vegan"]
    result = evaluate_recipe(meal([requirement()], tags=["vegan"]), constraints)
    assert result.estimated_additional_cost == Decimal("0.00")
    assert [item.name for item in result.covered_ingredients] == ["rice"]
    assert result.missing_ingredients == []

    unknown = evaluate_recipe(
        meal([requirement()]), MealSearchConstraints(budget=100, available_ingredients=["unknown"])
    )
    empty = evaluate_recipe(meal([requirement()]), MealSearchConstraints(budget=100))
    assert unknown == empty
    assert empty.estimated_additional_cost == Decimal("24.00")


@pytest.mark.parametrize(
    "quantity,unit,reference_quantity,price,expected",
    [
        ("220", "g", "100", "28", "62"),
        ("15", "ml", "100", "20", "3.00"),
        ("3", "piece", "1", "7", "21.00"),
        ("1", "g", "3", "1", "1"),
        ("1", "g", "1000", "0.01", "1"),
    ],
)
def test_proportional_cost_and_conservative_whole_twd(
    quantity, unit, reference_quantity, price, expected
):
    item = requirement(
        quantity=quantity, unit=unit, reference_quantity=reference_quantity, price=price
    )
    result = evaluate_recipe(meal([item]), MealSearchConstraints(budget=100))
    assert result.missing_ingredients[0].estimated_cost == Decimal(expected)
    assert result.estimated_additional_cost == Decimal(expected)


@pytest.mark.parametrize("budget,feasible", [("41.99", False), ("42", True), ("42.01", True)])
def test_summed_cost_and_exact_budget_boundary(budget, feasible):
    items = [
        requirement(),
        requirement("cooking oil", "10", "ml", "100", "15"),
        requirement("egg", "2", "piece", "1", "8"),
    ]
    result = evaluate_recipe(meal(items), MealSearchConstraints(budget=budget))
    assert (result is not None) == feasible
    if result:
        assert result.estimated_additional_cost == Decimal("42")
        assert sum(item.estimated_cost for item in result.missing_ingredients) == Decimal("42")
    covered = evaluate_recipe(
        meal(items), MealSearchConstraints(budget=18, available_ingredients=["rice"])
    )
    assert covered.estimated_additional_cost == Decimal("18")
    assert [item.name for item in covered.covered_ingredients] == ["rice"]
    assert [item.name for item in covered.missing_ingredients] == ["cooking oil", "egg"]


def test_zero_budget_requires_pantry_coverage_or_zero_price():
    constraints = MealSearchConstraints(budget=0, available_ingredients=["rice"])
    assert evaluate_recipe(meal([requirement()]), constraints) is not None
    assert evaluate_recipe(meal([requirement("egg", "1", "piece", "1", "8")]), constraints) is None
    free = evaluate_recipe(meal([requirement("water", "200", "ml", "100", "0")]), constraints)
    assert free.estimated_additional_cost == Decimal("0.00")
    assert free.missing_ingredients[0].name == "water"
    tiny = requirement(quantity="1", reference_quantity="1000", price="0.01")
    assert evaluate_recipe(meal([tiny]), MealSearchConstraints(budget=0)) is None


@pytest.mark.parametrize("problem", ["absent", "unit", "currency", "quantity", "negative", "nan"])
def test_unusable_price_excludes_only_missing_requirement(problem):
    item = requirement(price=None if problem == "absent" else "12")
    if problem != "absent":
        price = item.ingredient.prices[0]
        if problem == "unit":
            price.unit = "ml"
        elif problem == "currency":
            price.currency = "USD"
        elif problem == "quantity":
            price.quantity = Decimal("0")
        elif problem == "negative":
            price.estimated_price = Decimal("-1")
        else:
            price.estimated_price = Decimal("NaN")
    assert evaluate_recipe(meal([item]), MealSearchConstraints(budget=100)) is None
    assert (
        evaluate_recipe(
            meal([item]), MealSearchConstraints(budget=0, available_ingredients=["rice"])
        )
        is not None
    )


def test_latest_compatible_price_with_stable_timestamp_tie():
    item = requirement(quantity="100")
    prices = item.ingredient.prices
    prices.extend(
        [
            IngredientPrice(
                id=id,
                quantity=Decimal("100"),
                unit=unit,
                estimated_price=Decimal(amount),
                currency=currency,
                observed_at=when,
            )
            for id, unit, amount, currency, when in [
                (2, "g", "14", "TWD", OBSERVED_AT + timedelta(days=1)),
                (3, "g", "15", "TWD", (OBSERVED_AT + timedelta(days=1)).replace(tzinfo=None)),
                (4, "ml", "99", "TWD", OBSERVED_AT + timedelta(days=2)),
                (5, "g", "99", "USD", OBSERVED_AT + timedelta(days=2)),
            ]
        ]
    )
    result = evaluate_recipe(meal([item]), MealSearchConstraints(budget=15))
    assert result.estimated_additional_cost == Decimal("15.00")


@pytest.mark.parametrize(
    "restriction", ["pork", "beef", "chicken", "seafood", "peanut", "dairy", "egg", "soy", "gluten"]
)
@pytest.mark.parametrize("field", ["restrictions", "excluded_ingredients"])
def test_declared_category_tags_are_hard_constraints(restriction, field):
    request = MealSearchConstraints(
        budget=100, available_ingredients=["rice"], **{field: [restriction]}
    )
    forbidden = meal([requirement()], tags=[f"contains-{restriction}"])
    allowed = meal([requirement()], tags=["vegan", "vegetarian"])
    assert evaluate_recipe(forbidden, request) is None
    assert evaluate_recipe(allowed, request) is not None


@pytest.mark.parametrize("diet", ["vegetarian", "vegan"])
def test_diets_require_positive_declared_tags_and_reject_contradictions(diet):
    request = MealSearchConstraints(budget=100, restrictions=[diet])
    assert evaluate_recipe(meal([requirement()], tags=["vegetarian", "vegan"]), request)
    assert evaluate_recipe(meal([requirement()], tags=["contains-seafood"]), request) is None
    assert evaluate_recipe(meal([requirement()]), request) is None
    assert evaluate_recipe(meal([requirement()], tags=[diet, "contains-chicken"]), request) is None
    eggs = meal([requirement()], tags=["vegetarian", "contains-egg"])
    assert (evaluate_recipe(eggs, request) is not None) == (diet == "vegetarian")


def test_explicit_exclusions_apply_to_optional_and_pantry_covered_ingredients():
    optional = requirement("onion", optional=True, price=None)
    recipe = meal([requirement(), optional], tags=["contains-egg"])
    pantry = ["rice", "onion"]
    assert (
        evaluate_recipe(
            recipe,
            MealSearchConstraints(
                budget=0, available_ingredients=pantry, excluded_ingredients=["onion"]
            ),
        )
        is None
    )
    assert (
        evaluate_recipe(
            recipe,
            MealSearchConstraints(budget=0, available_ingredients=pantry, restrictions=["egg"]),
        )
        is None
    )
    result = evaluate_recipe(
        recipe, MealSearchConstraints(budget=0, available_ingredients=["rice"])
    )
    assert result.missing_ingredients == []
    assert [item.name for item in result.covered_ingredients] == ["rice"]


@pytest.mark.parametrize("problem", ["empty", "unit", "quantity", "nan"])
def test_invalid_required_data_cannot_be_feasible(problem):
    item = requirement()
    if problem == "unit":
        item.unit = "tsp"
    elif problem == "quantity":
        item.quantity = Decimal("0")
    elif problem == "nan":
        item.quantity = Decimal("NaN")
    assert (
        evaluate_recipe(
            meal([] if problem == "empty" else [item]),
            MealSearchConstraints(budget=100, available_ingredients=["rice"]),
        )
        is None
    )


def test_ranking_cost_missing_count_name_and_id_is_repeatable():
    candidates = [
        meal([requirement(quantity="100", price="4")], name="Cheapest", id=4),
        meal([requirement(quantity="100", price="5")], name="alpha", id=2),
        meal([requirement(quantity="100", price="5")], name="Alpha", id=1),
        meal([requirement(quantity="100", price="5")], name="Zulu", id=3),
        meal(
            [requirement(quantity="100", price="2"), requirement("onion", "100", price="3")],
            name="Aardvark",
            id=5,
        ),
        meal([requirement(quantity="100", price="6")], name="Too costly", id=6),
        meal([requirement(price="0")], name="Forbidden free", id=7, tags=["contains-pork"]),
    ]
    request = MealSearchConstraints(budget=5, restrictions=["pork"], limit=4)
    result = recommend_from_candidates(candidates, request)
    assert result.total_feasible == 5
    assert [item.id for item in result.recommendations] == [4, 1, 2, 3]
    assert recommend_from_candidates(reversed(candidates), request) == result
    empty = recommend_from_candidates(
        candidates, MealSearchConstraints(budget=0, restrictions=["pork"])
    )
    assert empty.total_feasible == 0
    assert empty.recommendations == []


def test_catalog_evaluation_eager_loads_without_n_plus_one(seeded_engine):
    statements = []

    def record_query(connection, cursor, statement, parameters, context, executemany):
        statements.append(statement)

    event.listen(seeded_engine, "before_cursor_execute", record_query)
    try:
        with Session(seeded_engine) as session:
            result = recommend_meals(session, MealSearchConstraints(budget=100000, limit=100))
        assert result.total_feasible == 100
        assert len(statements) <= 5
        assert all(statement.lstrip().upper().startswith("SELECT") for statement in statements)
    finally:
        event.remove(seeded_engine, "before_cursor_execute", record_query)
