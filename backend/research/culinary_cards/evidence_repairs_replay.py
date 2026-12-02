"""Verify the manifest on the original 888 with the production Phase 1 evaluator."""

import json
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import get_args

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.core.database import Base
from app.core.quantity_estimates import usable_quantity_estimate
from app.core.recipe_quality import in_recipe_scope
from app.data.promote_evidence_repairs import MANIFEST, OPERATIONAL, promote_evidence_repairs
from app.data.promote_quantity_estimates import promote_quantity_estimates
from app.data.promote_source_quantities import promote_source_quantities
from app.repositories.recipes import list_recipe_candidates
from app.schemas.constraints import MealSearchConstraints, Restriction
from app.services.recommendations import evaluate_recipe, reference_price
from research.culinary_cards.evidence_repairs_build import AUDIT, SNAPSHOT
from research.phase1.snapshot import candidates, columns, load

REPORT = Path(__file__).with_name("evidence_repairs_replay.json")
STAPLES = [
    "water",
    "salt",
    "sugar",
    "cooking oil",
    "soy sauce",
    "garlic",
    "rice",
    "egg",
    "black pepper",
    "flour",
    "onion",
    "ginger",
    "vinegar",
    "cornstarch",
]
SCENARIOS = {
    "unlimited": {},
    "budget_300": {"budget": 300},
    "budget_1000": {"budget": 1000},
    "budget_300_with_staples": {"budget": 300, "available_ingredients": STAPLES},
    **{name: {"restrictions": [name]} for name in get_args(Restriction)},
}


def state(recipes, clock):
    prices = {}

    def lookup(item, currency, *, unit=None):
        key = (item.ingredient_id, currency, unit or item.unit)
        if key not in prices:
            prices[key] = reference_price(item, currency, now=clock, unit=unit)
        return prices[key]

    lines = {}
    archive = {}
    price_rows = {}
    meals = [r for r in recipes if in_recipe_scope(r, "meals")]
    meal_ids = {r.id for r in meals}
    for r in recipes:
        row = r.import_record
        archive[r.id] = (
            columns(r),
            {k: v for k, v in columns(row).items() if k != "data"},
            {k: v for k, v in row.data.items() if k not in OPERATIONAL},
            tuple(
                sorted(
                    (i.ingredient_id, i.source_measure, i.unit, i.is_optional)
                    for i in r.ingredients
                )
            ),
        )
        for i in r.ingredients:
            estimate = usable_quantity_estimate(i)
            lines[r.id, i.ingredient.normalized_name] = (
                "authored" if i.quantity is not None else "estimate" if estimate else "unknown",
                i.quantity or (estimate and estimate["quantity"]),
                i.is_optional,
                r.id in meal_ids,
                lookup(i, "TWD", unit=estimate["unit"] if estimate else i.unit) is not None,
            )
            if i.ingredient_id not in price_rows:
                price_rows[i.ingredient_id] = [
                    (columns(p), columns(p.daily_reference), columns(p.observation))
                    for p in i.ingredient.prices
                ]
    eligible, exclusions = {}, {}
    for scenario, request in SCENARIOS.items():
        constraints = MealSearchConstraints(**({"budget": None} | request))
        excluded = Counter()
        eligible[scenario] = {
            r.id
            for r in meals
            if evaluate_recipe(r, constraints, excluded=excluded, price_lookup=lookup)
        }
        exclusions[scenario] = dict(sorted(excluded.items()))
    return lines, archive, price_rows, eligible, exclusions


def compare(before, after, repairs, recipes):
    old_lines, old_archive, old_prices, old_eligible, old_exclusions = before
    lines, archive, prices, eligible, exclusions = after
    assert archive == old_archive and prices == old_prices and lines.keys() == old_lines.keys()
    recovered = [
        key for key in lines if old_lines[key][0] == "unknown" and lines[key][0] != "unknown"
    ]
    assert len(recovered) == repairs["quantities_applied"]
    assert all(old_lines[key] == lines[key] for key in lines.keys() - set(recovered))
    by_id = {r.id: r for r in recipes}
    scenarios = {}
    for name, ids in eligible.items():
        gained, lost = sorted(ids - old_eligible[name]), sorted(old_eligible[name] - ids)
        scenarios[name] = {
            "before": len(old_eligible[name]),
            "after": len(ids),
            "gained": [{"id": rid, "name": by_id[rid].name} for rid in gained],
            "lost": [{"id": rid, "name": by_id[rid].name} for rid in lost],
            "excluded_before": old_exclusions[name],
            "excluded_after": exclusions[name],
        }
    return {
        "promotion": repairs,
        "quantity_lines_before": dict(Counter(value[0] for value in old_lines.values())),
        "quantity_lines_after": dict(Counter(value[0] for value in lines.values())),
        "recovered_by_source": dict(
            sorted(Counter(by_id[rid].import_record.source for rid, _ in recovered).items())
        ),
        "recovered_lines_with_existing_price": sum(lines[key][4] for key in recovered),
        "recovered_required_meal_lines": sum(
            not lines[key][2] and lines[key][3] for key in recovered
        ),
        "recovered_recipes": len({rid for rid, _ in recovered}),
        "scenarios": scenarios,
    }


def replay():
    frozen, source_hash = load(SNAPSHOT)
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    audit = json.loads(AUDIT.read_text(encoding="utf-8"))
    assert manifest["snapshot_sha256"] == audit["snapshot_sha256"] == source_hash
    clock = datetime.fromisoformat(frozen["captured_at"])
    engine = create_engine("sqlite://")
    try:
        Base.metadata.create_all(engine)
        with Session(engine) as session, session.begin():
            session.add_all(candidates(frozen))
        runs = {}
        for refreshed in (False, True):
            with Session(engine) as session:
                if refreshed:
                    estimates = promote_quantity_estimates(session, dry_run=False)
                    session.flush()
                    si = promote_source_quantities(session, dry_run=False)
                    session.flush()
                recipes = list_recipe_candidates(session)
                before = state(recipes, clock)
                preview = promote_evidence_repairs(session)
                assert not session.dirty
                repairs = promote_evidence_repairs(session, dry_run=False)
                assert preview["quantities_planned"] == repairs["quantities_applied"]
                assert preview["restrictions_planned"] == repairs["restrictions_applied"]
                assert repairs["recipes_skipped_for_drift"] == 0
                assert promote_evidence_repairs(session)["recipes_updated"] == 0
                session.flush()
                after = state(list_recipe_candidates(session), clock)
                runs["after_estimate_refresh_and_si" if refreshed else "original"] = compare(
                    before, after, repairs, recipes
                )
                session.rollback()
    finally:
        engine.dispose()
    return {
        "snapshot_sha256": source_hash,
        "frozen_price_clock": clock.isoformat(),
        "original_recipes": len(frozen["recipes"]),
        "staples": STAPLES,
        "restrictions_audited": len(audit["recipes"]),
        "restriction_holds": sum(len(row["holds"]) for row in audit["recipes"]),
        "estimate_refresh": estimates,
        "source_si": si,
        **runs,
    }


if __name__ == "__main__":
    REPORT.write_text(json.dumps(replay(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
