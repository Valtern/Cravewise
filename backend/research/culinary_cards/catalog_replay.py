"""Replay reviewed catalog changes on public data and count actual feasible meals."""

import argparse
import gzip
import hashlib
import json
from collections import Counter
from datetime import datetime
from pathlib import Path

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.core.database import Base
from app.core.recipe_quality import in_recipe_scope
from app.data.promote_discovery_catalog import load_bundle, promote_discovery_catalog
from app.data.promote_evidence_repairs import promote_evidence_repairs
from app.data.promote_quantity_estimates import promote_quantity_estimates
from app.data.promote_source_quantities import promote_source_quantities
from app.models import Ingredient
from app.repositories.recipes import list_recipe_candidates
from app.schemas.constraints import MealSearchConstraints
from app.services.recommendations import evaluate_recipe, reference_price
from research.culinary_cards.verify_delivery import BASELINE, verify_sources
from research.everyday_sources import replay as everyday_sources
from research.phase1.snapshot import candidates, columns, encoded, load, model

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
    "all_meals": {},
    "budget_300": {"budget": 300},
    "budget_1000": {"budget": 1000},
    "budget_300_with_staples": {"budget": 300, "available_ingredients": STAPLES},
    "vegetarian": {"restrictions": ["vegetarian"]},
    "vegan": {"restrictions": ["vegan"]},
    "no_pork": {"restrictions": ["pork"]},
}


def seed_public(session, data):
    recipes = candidates(data)
    used = {line.ingredient.id for r in recipes for line in r.ingredients}
    session.add_all(recipes)
    session.add_all(
        model(Ingredient, row["ingredient"])
        for row in data["ingredients"]
        if row["ingredient"]["id"] not in used
    )
    session.flush()
    # Keep the source objects alive during replay. SQLite normalizes decimals
    # and drops timezone offsets when SQLAlchemy reloads expired objects.
    return recipes


def meal_counts(session, date):
    recipes = [r for r in list_recipe_candidates(session) if in_recipe_scope(r, "meals")]
    price_cache = {}

    def price_at_date(line, currency, *, unit=None):
        key = (line.ingredient_id, currency, unit or line.unit)
        if key not in price_cache:
            price_cache[key] = reference_price(line, currency, now=date, unit=unit)
        return price_cache[key]

    result = {}
    for name, request in SCENARIOS.items():
        constraints = MealSearchConstraints.model_validate({"budget": None, **request})
        excluded = Counter()
        ids = sorted(
            r.id
            for r in recipes
            if evaluate_recipe(r, constraints, price_lookup=price_at_date, excluded=excluded)
            is not None
        )
        result[name] = {"count": len(ids), "ids": ids, "excluded": dict(excluded)}
    return result


def snapshot_database(session, source):
    recipes = list_recipe_candidates(session)
    ingredients = session.scalars(select(Ingredient).order_by(Ingredient.id))
    return {
        **source,
        "environment": "isolated-everyday-and-source-quantity-replay",
        "recipes": [
            {
                "recipe": columns(r),
                "import": columns(r.import_record),
                "tags": [columns(tag) for tag in r.tags],
                "lines": [columns(i) for i in r.ingredients],
            }
            for r in recipes
        ],
        "ingredients": [
            {
                "ingredient": columns(i),
                "prices": [
                    {
                        "price": columns(p),
                        "daily": columns(p.daily_reference),
                        "observation": columns(p.observation),
                    }
                    for p in i.prices
                ],
            }
            for i in ingredients
        ],
    }


def replay(snapshot_path, report_path, *, augmented=False):
    baseline, old_sha = load(BASELINE)
    clock = datetime.fromisoformat(baseline["captured_at"])
    engine = create_engine("sqlite://")
    with Session(engine) as session, session.begin():
        Base.metadata.create_all(engine)
        originals = seed_public(session, baseline)
        counts = {"original": meal_counts(session, clock)}
        additional_changes = {}
        if augmented:
            additional_changes["estimate_refresh"] = promote_quantity_estimates(
                session, dry_run=False
            )
            session.flush()
        repairs = promote_source_quantities(session, dry_run=False)
        session.flush()
        if augmented:
            additional_changes["reviewed_evidence"] = promote_evidence_repairs(
                session, dry_run=False
            )
            session.flush()
        counts["repairs_only"] = meal_counts(session, clock)
        bundle = load_bundle("everyday")
        added = promote_discovery_catalog(session, bundle=bundle, dry_run=False)
        session.flush()
        counts["with_everyday"] = meal_counts(session, clock)
        if augmented:
            sourced = everyday_sources.load_bundle()
            additional_changes["sourced_dishes"] = everyday_sources.promote_everyday_sources(
                session, sourced, dry_run=False
            )
            session.flush()
            counts["with_sourced_dishes"] = meal_counts(session, clock)
            assert everyday_sources.promote_everyday_sources(session, sourced)["recipes_added"] == 0
            assert promote_evidence_repairs(session)["recipes_updated"] == 0
        assert promote_source_quantities(session)["quantities_repaired"] == 0
        assert promote_discovery_catalog(session, bundle=bundle)["recipes_added"] == 0
        data = snapshot_database(session, baseline)
        if augmented:
            data["environment"] = "isolated-culinary-evidence-and-everyday-source-replay"
        assert len(originals) == len(baseline["recipes"])
    engine.dispose()
    raw = json.dumps(data, default=encoded, sort_keys=True, ensure_ascii=False).encode()
    # The snapshot exporter serializes Decimal and date as strings.
    verified = verify_sources(baseline, json.loads(raw))
    snapshot_path.write_bytes(gzip.compress(raw, mtime=0))
    report = {
        "before_sha256": old_sha,
        "after_sha256": hashlib.sha256(raw).hexdigest(),
        "price_clock": clock.isoformat(),
        "staple_pantry": STAPLES,
        "repairs": repairs,
        "addition": added,
        **additional_changes,
        "fidelity": verified,
        "scenarios": counts,
    }
    report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", required=True, type=Path)
    parser.add_argument("--report", required=True, type=Path)
    parser.add_argument(
        "--augmented",
        action="store_true",
        help="Include reviewed historic estimates, restrictions and additional sourced dishes",
    )
    args = parser.parse_args()
    print(replay(args.snapshot, args.report, augmented=args.augmented)["after_sha256"])
