"""Read-only development audit of budget capabilities and operational price quality."""

import argparse
import json
from collections import Counter
from decimal import Decimal
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import engine_for_url
from app.core.quantity_estimates import usable_quantity_estimate
from app.data.seed_catalog import check_development_target
from app.repositories.recipes import list_recipe_candidates
from app.schemas.constraints import MealSearchConstraints
from app.services.recommendations import evaluate_recipe, recommend_from_candidates

COMMON_PANTRY = [
    "salt",
    "sugar",
    "butter",
    "egg",
    "water",
    "plain flour",
    "black pepper",
    "cooking oil",
    "milk",
    "olive oil",
    "baking powder",
    "brown sugar",
]


def audit_catalog(session: Session) -> dict:
    recipes = list_recipe_candidates(session)
    results = [evaluate_recipe(r, MealSearchConstraints(budget=None)) for r in recipes]
    blockers = Counter()
    unpriced = set()
    evidence = Counter()
    quantity_models = 0
    zero_fallback = mostly_supported = 0
    nearest = []
    frequency = Counter()
    for recipe, result in zip(recipes, results, strict=True):
        if result is None:
            raise ValueError("Active recipe is malformed or unexpectedly safety-blocked")
        counts = Counter()
        for item in recipe.ingredients:
            if not item.is_optional:
                frequency[item.ingredient.normalized_name] += 1
            quantity_models += usable_quantity_estimate(item) is not None
        for line in result.missing_ingredients:
            if line.cost_unavailable_reason:
                blockers[line.cost_unavailable_reason] += 1
                counts[line.cost_unavailable_reason] += 1
                if line.cost_unavailable_reason == "unpriced":
                    unpriced.add(
                        (
                            line.name,
                            line.quantity_estimate["unit"] if line.quantity_estimate else line.unit,
                        )
                    )
            else:
                counts[line.pricing.evidence_class] += 1
                evidence[line.pricing.evidence_class] += 1
        zero_fallback += counts["synthetic"] == 0
        supported = sum(
            counts[k]
            for k in [
                "direct_official",
                "standard_unit",
                "edible_yield",
                "modeled",
                "category_estimate",
            ]
        )
        mostly_supported += supported * 2 >= len(result.missing_ingredients)
        nearest.append(
            {
                "id": recipe.id,
                "name": recipe.name,
                "composition": dict(counts),
                "complete_cost": str(result.estimated_additional_cost)
                if result.estimated_additional_cost is not None
                else None,
            }
        )
    modes = {}
    for label, pantry in [("empty", []), ("common12", COMMON_PANTRY)]:
        for budget in [None, 1000, 0]:
            modes[f"{label}_{budget}"] = sum(
                evaluate_recipe(
                    r, MealSearchConstraints(budget=budget, available_ingredients=pantry)
                )
                is not None
                for r in recipes
            )
    pages = [
        recommend_from_candidates(recipes, MealSearchConstraints(budget=None, limit=100, offset=n))
        for n in range(0, len(recipes) + 100, 100)
    ]
    complete = [r for r in results if r.estimated_additional_cost is not None]
    numeric = [evaluate_recipe(r, MealSearchConstraints(budget=1000)) for r in recipes]
    for result in filter(None, numeric):
        if (
            sum((i.estimated_cost for i in result.missing_ingredients), Decimal(0))
            != result.estimated_additional_cost
        ):
            raise ValueError("Displayed line sum differs from budget total")
    return {
        "active_recipes": len(recipes),
        "sources": dict(Counter(r.import_record.source for r in recipes)),
        "complete_costs": len(complete),
        "approximate_complete": sum(r.cost_is_approximate for r in complete),
        "quantity_estimates": quantity_models,
        "blocker_lines": dict(blockers),
        "unpriced_pairs": len(unpriced),
        "unpriced_dimensions": sorted(unpriced),
        "required_line_evidence": dict(evidence),
        "recipes_zero_synthetic_lines": zero_fallback,
        "recipes_majority_supported_lines": mostly_supported,
        "modes": modes,
        "common_pantry": COMMON_PANTRY,
        "highest_frequency_required": frequency.most_common(15),
        "nearest_to_complete": sorted(
            (r for r in nearest if r["complete_cost"] is None),
            key=lambda r: (
                r["composition"].get("unknown_quantity", 0) + r["composition"].get("unpriced", 0),
                r["name"],
            ),
        )[:15],
        "all_pages": {
            "sizes": [len(p.recommendations) for p in pages],
            "unique_ids": len({r.id for p in pages for r in p.recommendations}),
            "single_revision": len({p.catalog_revision for p in pages}) == 1,
        },
        "exact_line_sums_verified": True,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expected-host", required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    url = get_settings().sqlalchemy_database_url
    check_development_target(url, args.expected_host)
    engine = engine_for_url(url)
    try:
        with Session(engine) as session, session.begin():
            session.execute(text("SET TRANSACTION READ ONLY"))
            result = audit_catalog(session)
        args.report.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        print(
            json.dumps(
                {
                    k: v
                    for k, v in result.items()
                    if k
                    in {
                        "active_recipes",
                        "complete_costs",
                        "modes",
                        "blocker_lines",
                        "unpriced_pairs",
                    }
                },
                indent=2,
            )
        )
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
