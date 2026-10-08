"""Explicit read-only development audit using the customer evaluator itself."""

import argparse
import json
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import engine_for_url
from app.core.ingredients import UNITS
from app.data.seed_catalog import check_development_target
from app.models import Ingredient, Recipe
from app.repositories.recipes import list_recipe_candidates
from app.schemas.constraints import MealSearchConstraints
from app.services.recommendations import (
    evaluate_recipe,
    recommend_from_candidates,
    reference_price,
    safety_blockers,
)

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


def audit_candidates(candidates: list[Recipe]) -> dict:
    numeric = MealSearchConstraints(budget=1000, limit=100)
    unlimited = MealSearchConstraints(budget=None, limit=100)
    combinations, lines, pairs = Counter(), Counter(), set()
    rows = []
    for recipe in candidates:
        blockers = safety_blockers(recipe, numeric)
        for item in recipe.ingredients:
            if item.is_optional:
                continue
            if item.quantity is None:
                blockers.add("unknown_quantity")
                lines["unknown_quantity"] += 1
            if item.unit not in UNITS:
                blockers.add("unsupported_unit")
                lines["unsupported_unit"] += 1
            if reference_price(item, "TWD") is None:
                blockers.add("unpriced")
                lines["unpriced"] += 1
                pairs.add((item.ingredient.normalized_name, item.unit))
        match = evaluate_recipe(recipe, unlimited)
        priced = evaluate_recipe(recipe, numeric)
        if match is None and not safety_blockers(recipe, unlimited):
            blockers.add("invalid_requirements")
        if match is not None and match.estimated_additional_cost is not None:
            if match.estimated_additional_cost > numeric.budget:
                blockers.add("over_budget")
        combinations["+".join(sorted(blockers)) or "none"] += 1
        rows.append(
            {
                "id": recipe.id,
                "name": recipe.name,
                "pantry_usable": match is not None,
                "empty_pantry_cost_complete": match is not None
                and match.estimated_additional_cost is not None,
                "within_1000": priced is not None,
                "blockers": sorted(blockers),
            }
        )
    setups = {}
    for name, budget, pantry in [
        ("empty_1000", 1000, []),
        ("empty_no_limit", None, []),
        ("empty_zero", 0, []),
        ("common_no_limit", None, COMMON_PANTRY),
        ("common_100", 100, COMMON_PANTRY),
        ("common_zero", 0, COMMON_PANTRY),
    ]:
        constraints = MealSearchConstraints(budget=budget, available_ingredients=pantry, limit=100)
        result = recommend_from_candidates(candidates, constraints)
        assert result == recommend_from_candidates(reversed(candidates), constraints)
        setups[name] = {
            "total": result.total_feasible,
            "top_ten": [
                {
                    "id": r.id,
                    "name": r.name,
                    "covered": len(r.covered_ingredients),
                    "missing": len(r.missing_ingredients),
                    "cost": str(r.estimated_additional_cost)
                    if r.estimated_additional_cost is not None
                    else None,
                }
                for r in result.recommendations[:10]
            ],
        }
    return {
        "policy": "pantry-budget-modes-v1",
        "recipes": len(candidates),
        "pantry_usable": sum(row["pantry_usable"] for row in rows),
        "empty_pantry_cost_complete": sum(row["empty_pantry_cost_complete"] for row in rows),
        "blocker_combinations": dict(sorted(combinations.items())),
        "blocked_line_counts": dict(lines),
        "unpriced_required_pairs": len(pairs),
        "setups": setups,
        "recipe_capabilities": rows,
        "ranking": "coverage fraction, covered count, numeric-mode cost, missing count, name, id",
        "determinism_verified": True,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expected-host", required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    url = get_settings().sqlalchemy_database_url
    check_development_target(url, args.expected_host)
    engine = engine_for_url(url)
    try:
        with Session(engine) as session, session.begin():
            if engine.dialect.name == "postgresql":
                session.execute(text("SET TRANSACTION READ ONLY"))
            report = audit_candidates(list_recipe_candidates(session))
            report["canonical_names"] = sorted(session.scalars(select(Ingredient.normalized_name)))
            report["inactive_recipes"] = session.scalar(
                select(func.count()).select_from(Recipe).where(Recipe.is_active.is_(False))
            )
            report["development_read_only"] = True
            report["captured_at"] = datetime.now(UTC).isoformat()
        args.report.write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
        )
        print(
            json.dumps(
                {
                    key: report[key]
                    for key in (
                        "recipes",
                        "pantry_usable",
                        "empty_pantry_cost_complete",
                        "blocker_combinations",
                        "blocked_line_counts",
                        "unpriced_required_pairs",
                    )
                }
            )
        )
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
