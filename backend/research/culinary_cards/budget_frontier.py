"""Count every missing quantity and compatible price behind the hard budget filter."""

import argparse
import json
from collections import Counter
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from app.core.recipe_quality import in_recipe_scope
from app.schemas.constraints import MealSearchConstraints
from app.services.recommendations import evaluate_recipe, reference_price
from research.phase1.snapshot import candidates, load


def analyze(snapshot_path, budget):
    snapshot, digest = load(snapshot_path)
    clock = datetime.fromisoformat(snapshot["captured_at"])
    meals = [r for r in candidates(snapshot) if in_recipe_scope(r, "meals")]
    unlimited = MealSearchConstraints(budget=None)
    hard = unlimited.model_copy(update={"budget": budget})
    prices = {}

    def lookup(item, currency, *, unit=None):
        key = (item.ingredient_id, currency, unit or item.unit)
        if key not in prices:
            prices[key] = reference_price(item, currency, now=clock, unit=unit)
        return prices[key]

    categories, single_blocker = Counter(), Counter()
    details = []
    for recipe in meals:
        card = evaluate_recipe(recipe, unlimited, price_lookup=lookup)
        if card is None:
            raise ValueError(f"Unexpected unconditional exclusion for {recipe.id}")
        affordable = evaluate_recipe(recipe, hard, price_lookup=lookup) is not None
        lines = {i.ingredient.normalized_name: i for i in recipe.ingredients}
        blockers = []
        partial_cost = Decimal(0)
        for missing in card.missing_ingredients:
            if missing.estimated_cost is not None:
                partial_cost += missing.estimated_cost
                continue
            line = lines[missing.name]
            reasons = set()
            if missing.cost_unavailable_reason == "unknown_quantity":
                reasons.add("quantity")
                # Even a perfect portion estimate cannot create a compatible reference.
                # Any available canonical-unit price counts toward this optimistic bound.
                if not any(lookup(line, "TWD", unit=u) for u in ("g", "ml", "piece")):
                    reasons.add("price")
            else:
                reasons.add("price" if missing.cost_unavailable_reason == "unpriced" else "unit")
            blockers.append({"ingredient": missing.name, "needs": sorted(reasons)})
        needs = sorted({kind for entry in blockers for kind in entry["needs"]})
        group = "+".join(needs) or ("affordable" if affordable else "over_budget")
        if partial_cost > budget and needs:
            group = "known_subtotal_over_budget"
        if affordable != (not blockers and partial_cost <= budget):
            raise ValueError(
                f"Line-level diagnostics did not reproduce hard eligibility: {recipe.id}"
            )
        categories[group] += 1
        if len(blockers) == 1 and partial_cost <= budget:
            single_blocker[blockers[0]["ingredient"]] += 1
        details.append(
            {
                "recipe_id": recipe.id,
                "known_subtotal_TWD": str(partial_cost),
                "group": group,
                "missing_evidence": blockers,
            }
        )
    return {
        "snapshot_sha256": digest,
        "frozen_clock": clock.isoformat(),
        "budget_TWD": str(budget),
        "pantry": [],
        "meals": len(meals),
        "groups": dict(sorted(categories.items())),
        "potential_ceiling_with_quantity_repairs_only": categories["affordable"]
        + categories["quantity"],
        "potential_ceiling_with_price_repairs_only": categories["affordable"] + categories["price"],
        "interpretation": (
            "Optimistic ceilings allow unresolved amounts or prices to fit the remaining budget. "
            "An ingredient with an unknown amount and no price in any supported unit needs both. "
            "Each recipe needs evidence for every missing required ingredient."
        ),
        "single_blocking_ingredients": dict(single_blocker.most_common()),
        "recipes": details,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", required=True, type=Path)
    parser.add_argument("--budget", type=Decimal, default=Decimal(300))
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    report = analyze(args.snapshot, args.budget)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", "utf-8")
    print(
        json.dumps(
            {k: v for k, v in report.items() if k not in {"recipes", "single_blocking_ingredients"}}
        )
    )
