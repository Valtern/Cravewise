"""Browse incomplete cost evidence without changing recommendation eligibility."""

import json
from collections.abc import Iterable
from datetime import UTC, datetime
from decimal import Decimal
from fractions import Fraction
from functools import cache
from hashlib import sha256

from sqlalchemy.orm import Session

from app.core.ingredients import UNITS, normalize_name
from app.core.quantity_estimates import quantity_estimate_lookup
from app.core.recipe_quality import in_recipe_scope
from app.models import Recipe
from app.repositories.recipes import list_recipe_candidates
from app.schemas.constraints import MealSearchConstraints
from app.schemas.incomplete_costs import IncompleteCostRecipe, IncompleteCostResponse
from app.services.query_router import guard_status
from app.services.recommendations import (
    confirmed_price_revision,
    evaluate_recipe,
    request_price_lookup,
)


def incomplete_costs_from_candidates(
    candidates: Iterable[Recipe], constraints: MealSearchConstraints
) -> IncompleteCostResponse:
    if guidance := guard_status(constraints.craving):
        return IncompleteCostResponse(guidance=guidance)
    budget = constraints.budget
    if budget is None or budget <= 0 or constraints.cook_now:
        return IncompleteCostResponse()

    # Evaluate every required line using the normal price and pantry rules.
    # The numeric evaluator stops at the first gap; its unrestricted-cost
    # evaluator preserves the evidence on the remaining lines.
    evaluation = MealSearchConstraints.model_validate(constraints.model_dump() | {"budget": None})
    price_lookup = request_price_lookup(datetime.now(UTC))

    confirmed = []
    unresolved = []
    for recipe in candidates:
        if not in_recipe_scope(recipe, constraints.recipe_scope):
            continue
        if any(item.unit not in UNITS for item in recipe.ingredients if not item.is_optional):
            continue
        estimate_lookup = cache(quantity_estimate_lookup(recipe))
        complete = evaluate_recipe(
            recipe, constraints, price_lookup=price_lookup, estimate_lookup=estimate_lookup
        )
        if complete is not None:
            confirmed.append(complete)
            continue
        result = evaluate_recipe(
            recipe, evaluation, price_lookup=price_lookup, estimate_lookup=estimate_lookup
        )
        if result is None or result.estimated_additional_cost is not None:
            continue
        priced_lines = [
            item.estimated_cost
            for item in result.missing_ingredients
            if item.estimated_cost is not None
        ]
        subtotal = sum(priced_lines, Decimal(0))
        if subtotal <= budget:
            unresolved.append((result, subtotal if priced_lines else None))

    def pantry_order(entry):
        result, _ = entry
        covered, missing = len(result.covered_ingredients), len(result.missing_ingredients)
        return (
            -Fraction(covered, covered + missing),
            -covered,
            missing,
            normalize_name(result.name),
            result.id,
        )

    unresolved.sort(key=pantry_order)
    revision = sha256(
        json.dumps([row.model_dump(mode="json") for row, _ in unresolved], sort_keys=True).encode()
    ).hexdigest()
    page = unresolved[constraints.offset : constraints.offset + constraints.limit]
    return IncompleteCostResponse(
        total_unresolved=len(unresolved),
        catalog_revision=revision,
        confirmed_price_revision=confirmed_price_revision(confirmed),
        recipes=[
            IncompleteCostRecipe(**row.model_dump(), known_subtotal=subtotal)
            for row, subtotal in page
        ],
    )


def browse_incomplete_costs(
    session: Session, constraints: MealSearchConstraints
) -> IncompleteCostResponse:
    def candidates():
        yield from list_recipe_candidates(session, scope=constraints.recipe_scope, serving=True)

    return incomplete_costs_from_candidates(candidates(), constraints)
