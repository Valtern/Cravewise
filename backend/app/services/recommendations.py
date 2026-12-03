"""Deterministic restrictions, pantry coverage, additional cost and ranking."""

import json
from collections import Counter
from collections.abc import Callable, Iterable
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from fractions import Fraction
from hashlib import sha256

from sqlalchemy.orm import Session

from app.core.exclusion_matching import matches_exclusion
from app.core.ingredient_relationships import related_forms
from app.core.ingredients import ANIMAL_TAGS, RESTRICTION_TAGS, UNITS, normalize_name
from app.core.modeled_prices import EVIDENCE_PRIORITY, model_payload, usable_model
from app.core.pricing import STALE_DAYS, purchase_cost
from app.core.quantity_estimates import quantity_estimate_lookup
from app.core.recipe_curation import safety_review, serving_instructions, uncertain_restrictions
from app.core.recipe_quality import in_recipe_scope, recipe_quality
from app.models import IngredientPrice, Recipe, RecipeIngredient
from app.repositories.recipes import catalog_distribution, list_recipe_candidates
from app.schemas.constraints import MealSearchConstraints
from app.schemas.recipes import recipe_summary
from app.schemas.recommendations import (
    IngredientRequirement,
    MissingIngredient,
    PricingProvenance,
    RecipeDiscovery,
    Recommendation,
    RecommendationResponse,
)
from app.services.semantic import rank_feasible, recipe_text, verifier_enabled


def price_basis(price: IngredientPrice) -> str:
    if model_payload(price) is not None:
        return "modeled_reference"
    if price.daily_reference:
        return "official_daily"
    return "official_observation" if price.observation else "legacy_fallback"


def price_evidence(price: IngredientPrice) -> str:
    if model_payload(price) is not None:
        return model_payload(price).get("evidence_class", "invalid")
    if price.daily_reference:
        conversion = price.daily_reference.data.get("conversion")
        return conversion["evidence_class"] if conversion else "direct_official"
    return "direct_official" if price.observation else "synthetic"


def reference_price(
    item: RecipeIngredient, currency: str, *, now: datetime | None = None, unit: str | None = None
) -> IngredientPrice | None:
    """Direct evidence, then standard conversion, then yield estimate, then fallback.

    Within an evidence class, prefer retail over wholesale, then newest/fingerprint.
    Thus direct wholesale beats a retail proxy; compatible freshness still applies.
    """
    today = ((now or datetime.now(UTC)).astimezone(UTC) + timedelta(hours=8)).date()
    usable = [
        price
        for price in item.ingredient.prices
        if price.currency == currency
        and price.unit == (unit or item.unit)
        and price.quantity.is_finite()
        and price.quantity > 0
        and price.estimated_price.is_finite()
        and price.estimated_price >= 0
        and (price.daily_reference is None or price.daily_reference.is_current)
        and (
            usable_model(price, today)
            if model_payload(price) is not None
            else (price.daily_reference is None and price.observation is None)
            or 0 <= (today - price.observed_at.date()).days <= STALE_DAYS
        )
        and price_evidence(price) in EVIDENCE_PRIORITY
    ]
    return max(
        usable,
        key=lambda price: (
            EVIDENCE_PRIORITY[price_evidence(price)],
            {"retail": 2, "wholesale": 1}.get(
                price.daily_reference.kind
                if price.daily_reference
                else price.observation.kind
                if price.observation
                else "legacy",
                0,
            ),
            # SQLite test data lacks timezone metadata; catalog timestamps are UTC.
            price.observed_at.replace(tzinfo=UTC)
            if price.observed_at.tzinfo is None
            else price.observed_at.astimezone(UTC),
            price.daily_reference.fingerprint
            if price.daily_reference
            else price.observation.fingerprint or ""
            if price.observation
            else str(price.id or ""),
        ),
        default=None,
    )


def safety_blockers(recipe: Recipe, constraints: MealSearchConstraints) -> set[str]:
    """Shared hard identity/restriction gate, independent of price capability."""
    reasons = set()
    if recipe.is_active is False:
        reasons.add("inactive")
    tags = {tag.name for tag in recipe.tags}
    uncertain = uncertain_restrictions(recipe)
    excluded = set(constraints.excluded_ingredients)
    ingredient_names = {
        normalize_name(item.ingredient.normalized_name) for item in recipe.ingredients
    }
    unresolved_oil = set()
    if "cooking oil" in ingredient_names:
        if "peanut oil" in excluded:
            unresolved_oil.add("peanut")
        if excluded & {"soy oil", "soybean oil"}:
            unresolved_oil.add("soy")
        if "vegetable oil" in excluded:
            excluded.add("cooking oil")
    if uncertain & (set(constraints.restrictions) | excluded | unresolved_oil):
        reasons.add("uncertain_restriction")
    blocked_tags = {
        f"contains-{name}" for name in [*constraints.restrictions, *excluded]
    } & RESTRICTION_TAGS
    if "vegetarian" in constraints.restrictions or "vegan" in constraints.restrictions:
        blocked_tags |= ANIMAL_TAGS
        diet = "vegan" if "vegan" in constraints.restrictions else "vegetarian"
        if diet not in tags:
            reasons.add("diet_not_declared")
    if "vegan" in constraints.restrictions:
        blocked_tags |= {"contains-dairy", "contains-egg"}
    if tags & blocked_tags:
        reasons.add("restriction")
    if not recipe.ingredients:
        reasons.add("no_ingredients")
    # Hard exclusions still apply to optional ingredients declared by the recipe.
    if excluded:
        row = recipe.import_record
        source_key = (row.source, row.external_id) if row else None
        if matches_exclusion(ingredient_names, excluded, source_key):
            reasons.add("explicit_exclusion")
    return reasons


def evaluate_recipe(
    recipe: Recipe,
    constraints: MealSearchConstraints,
    *,
    excluded: Counter | None = None,
    price_lookup: Callable[..., IngredientPrice | None] | None = None,
    estimate_lookup: Callable[[RecipeIngredient], dict | None] | None = None,
) -> Recommendation | None:
    lookup = price_lookup or reference_price

    def reject(reason: str):
        if excluded is not None:
            excluded[reason] += 1
        return None

    if safety_blockers(recipe, constraints):
        return reject("restrictions_or_exclusions")
    tags = {tag.name for tag in recipe.tags}
    unlimited = constraints.budget is None
    pantry = set(constraints.available_ingredients)
    if constraints.cook_now and any(
        not item.is_optional and normalize_name(item.ingredient.normalized_name) not in pantry
        for item in recipe.ingredients
    ):
        return reject("cook_now")
    covered = []
    missing = []
    total = Decimal(0)
    cost_complete = True
    approximate = False
    review = safety_review(recipe)
    display_measures = review.get("display_measures", {})
    estimate_lookup = estimate_lookup or quantity_estimate_lookup(recipe)
    for item in sorted(recipe.ingredients, key=lambda item: item.ingredient.normalized_name):
        if item.is_optional:
            continue
        if item.unit not in UNITS and not unlimited:
            return reject("unsupported_unit")
        if item.quantity is not None and (not item.quantity.is_finite() or item.quantity <= 0):
            return reject("invalid_quantity")
        if item.quantity is None and not item.source_measure and not unlimited:
            return reject("unknown_quantity")
        name = item.ingredient.normalized_name
        fields = {
            "name": name,
            "quantity": item.quantity,
            "unit": item.unit,
            "source_measure": display_measures.get(name, item.source_measure),
            "related_forms": related_forms(name),
        }
        if normalize_name(name) in pantry:
            covered.append(IngredientRequirement(**fields))
            continue
        reason = (
            "unknown_quantity"
            if item.quantity is None
            else "unsupported_unit"
            if item.unit not in UNITS
            else None
        )
        price = lookup(item, constraints.currency) if reason is None else None
        if reason is None and price is None:
            reason = "unpriced"
        quantity = item.quantity
        estimate = None
        if reason in {"unknown_quantity", "unpriced"}:
            estimate = estimate_lookup(item)
            if estimate:
                quantity = Decimal(estimate["quantity"])
                price = lookup(item, constraints.currency, unit=estimate["unit"])
                reason = None if price else "unpriced"
        # The existing zero-valued water reference proves zero portion cost
        # independently of amount. Keep the amount unknown, never invent water.
        zero_water = False
        if reason == "unknown_quantity" and fields["name"] == "water":
            price = lookup(item, constraints.currency)
            if price and price.estimated_price == 0:
                zero_water, reason = True, None
        if reason is not None:
            if not unlimited:
                return reject(reason)
            missing.append(
                MissingIngredient(
                    **fields,
                    estimated_cost=None,
                    pricing=None,
                    quantity_estimate=estimate,
                    cost_unavailable_reason=reason,
                )
            )
            cost_complete = False
            continue
        unrounded_cost, cost = (
            (Decimal(0), Decimal(0))
            if zero_water
            else purchase_cost(quantity, price.estimated_price, price.quantity)
        )
        approximate |= estimate is not None or price_evidence(price) in {
            "modeled",
            "category_estimate",
            "synthetic",
            "edible_yield",
        }
        origin = price.daily_reference or price.observation
        missing.append(
            MissingIngredient(
                **fields,
                estimated_cost=cost,
                quantity_estimate=estimate,
                pricing=PricingProvenance(
                    unrounded_line_cost=unrounded_cost,
                    quantity_independent_zero=zero_water,
                    basis=price_basis(price),
                    price_id=price.id,
                    source=price.source,
                    kind=origin.kind if origin else None,
                    observed_at=None if model_payload(price) is not None else price.observed_at,
                    modeled_on=model_payload(price).get("modeled_on")
                    if model_payload(price) is not None
                    else None,
                    model=model_payload(price),
                    fingerprint=origin.fingerprint if origin else None,
                    reference_quantity=price.quantity,
                    reference_unit=price.unit,
                    reference_price=price.estimated_price,
                    evidence_class=price_evidence(price),
                    conversion=price.daily_reference.data.get("conversion")
                    if price.daily_reference
                    else None,
                ),
            )
        )
        total += cost
    if not unlimited and total > constraints.budget:
        return reject("over_budget")
    return Recommendation(
        **recipe_summary(recipe).model_dump(),
        instructions=serving_instructions(recipe, review),
        tags=sorted(tags),
        covered_ingredients=covered,
        missing_ingredients=missing,
        estimated_additional_cost=total if cost_complete else None,
        cost_is_approximate=approximate if cost_complete else False,
    )


def request_price_lookup(now: datetime) -> Callable[..., IngredientPrice | None]:
    """Share one evidence date and price selection per ingredient/unit per request."""
    price_cache = {}

    def price_lookup(item: RecipeIngredient, currency: str, *, unit: str | None = None):
        key = (id(item.ingredient), currency, unit or item.unit)
        if key not in price_cache:
            price_cache[key] = reference_price(item, currency, now=now, unit=unit)
        return price_cache[key]

    return price_lookup


def confirmed_price_revision(confirmed: Iterable[Recommendation]) -> str:
    """Fingerprint all confirmed purchase evidence before craving ranking or pagination."""
    evidence = [
        row.model_dump(
            mode="json",
            include={
                "id",
                "estimated_additional_cost",
                "cost_is_approximate",
                "missing_ingredients",
            },
        )
        for row in sorted(confirmed, key=lambda row: row.id)
    ]
    return sha256(json.dumps(evidence, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def recommend_from_candidates(
    candidates: Iterable[Recipe],
    constraints: MealSearchConstraints,
    *,
    categories: dict[str, int] | None = None,
    ranker: Callable[[list[Recommendation]], tuple[list[Recommendation], str]] | None = None,
) -> RecommendationResponse:
    feasible = []
    eligible_recipes = []
    distribution, excluded = Counter(), Counter()
    category_total = 0
    price_lookup = request_price_lookup(datetime.now(UTC))

    for recipe in candidates:
        if recipe.is_active is False:
            continue
        review = recipe_quality(recipe)
        kind = (
            review["category"] if review else "main" if not recipe.import_record else "unreviewed"
        )
        if kind != "incomplete":
            distribution[kind] += 1
        if not in_recipe_scope(recipe, constraints.recipe_scope):
            continue
        category_total += 1
        result = evaluate_recipe(recipe, constraints, excluded=excluded, price_lookup=price_lookup)
        if result is not None:
            feasible.append(result)
            if ranker is None and constraints.craving:
                eligible_recipes.append(recipe)
    price_revision = (
        confirmed_price_revision(feasible)
        if constraints.budget is not None and constraints.budget > 0 and not constraints.cook_now
        else None
    )
    feasible.sort(
        key=lambda result: (
            -Fraction(
                len(result.covered_ingredients),
                max(1, len(result.covered_ingredients) + len(result.missing_ingredients)),
            ),
            -len(result.covered_ingredients),
            # No limit ranks by overlap and simplicity, independent of optional
            # costability. Numeric modes prefer lower cost after pantry relevance.
            result.estimated_additional_cost if constraints.budget is not None else Decimal(0),
            len(result.missing_ingredients),
            normalize_name(result.name),
            result.id,
        )
    )
    feasible, craving_status = (
        rank_craving(feasible, eligible_recipes, constraints.craving)
        if ranker is None
        else ranker(feasible)
    )
    categories = distribution if categories is None else categories
    categories = {kind: count for kind, count in categories.items() if kind != "incomplete"}
    return RecommendationResponse(
        discovery=RecipeDiscovery(
            catalog_total=sum(categories.values()),
            categories=categories,
            category_total=category_total,
            excluded=dict(excluded),
        ),
        craving_status=craving_status,
        confirmed_price_revision=price_revision,
        catalog_revision=sha256(
            json.dumps(
                [r.model_dump(mode="json") for r in feasible],
                sort_keys=True,
                separators=(",", ":"),
            ).encode()
        ).hexdigest(),
        total_feasible=len(feasible),
        recommendations=feasible[constraints.offset : constraints.offset + constraints.limit],
    )


def rank_craving(feasible, recipes, craving):
    documents, rerank_documents = {}, {}
    if craving:
        eligible = {row.id for row in feasible}
        verify = verifier_enabled()
        for recipe in recipes:
            if recipe.id in eligible:
                documents[recipe.id] = recipe_text(recipe)
                if verify:
                    from app.services.craving_reranker import recipe_evidence

                    rerank_documents[recipe.id] = recipe_evidence(recipe)
    return rank_feasible(feasible, documents, craving, rerank_documents=rerank_documents)


def recommend_meals(session: Session, constraints: MealSearchConstraints) -> RecommendationResponse:
    return recommend_from_candidates(
        list_recipe_candidates(session, scope=constraints.recipe_scope, serving=True),
        constraints,
        categories=catalog_distribution(session),
    )
