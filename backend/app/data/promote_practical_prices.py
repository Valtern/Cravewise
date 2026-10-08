"""Append scoped family estimates/final fallbacks; existing references stay intact."""

import argparse
import json
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import engine_for_url
from app.data.ingestion.mappings import PRACTICAL_CATALOG
from app.data.price_model import load_inputs, modeled_references
from app.data.price_model_promote import save_models
from app.data.quantity_model import build_quantity_estimate
from app.data.seed_catalog import check_development_target
from app.models import Ingredient, IngredientPrice
from app.repositories.recipes import list_recipe_candidates
from app.services.recommendations import reference_price

SOURCE = "CraveWise practical catalog fallback v1; placeholder, not a market quote"
OBSERVED_AT = datetime(2026, 10, 8, tzinfo=UTC)
# Reviewed dimensional family proxies; food identities/forms remain separate.
# Unsupported processed forms deliberately keep the honest final fallback.
FAMILIES = {
    "beef round roast": "beef",
    "turnip": "roots",
    "winter squash": "fruit_vegetables",
    "cooked rice": "grain_dry",
    "cooked pasta": "grain_dry",
    "whole grain bread": "grain_dry",
    "soy milk": "milk_liquid",
}


def promote_practical_prices(session: Session, *, dry_run: bool = True) -> dict:
    ingredients = {i.normalized_name: i for i in session.scalars(select(Ingredient))}
    pairs = {(i["name"], i["unit"]) for i in PRACTICAL_CATALOG["new_ingredients"]}
    pairs |= {(name, "ml" if name == "soy milk" else "g") for name in FAMILIES}
    for recipe in list_recipe_candidates(session):
        for item in recipe.ingredients:
            estimate = build_quantity_estimate(item)
            if estimate and reference_price(item, "TWD", unit=estimate["unit"]) is None:
                pairs.add((item.ingredient.normalized_name, estimate["unit"]))
    if any(name not in ingredients for name, _ in pairs):
        raise ValueError("Promote the reviewed practical catalog before its prices")
    inputs = load_inputs()
    inputs["families"] = inputs["families"] | FAMILIES
    inputs["practical_family_review"] = {
        "policy": "practical-family-proxy-v1",
        "families": FAMILIES,
        "limitations": (
            "Category estimates, not observations. Cooked grains use dry-grain family rates "
            "without water/yield credit; bread includes processing uncertainty. Soy milk uses "
            "the milk beverage family solely as a price proxy, with no dairy identity claim. "
            "The existing upper-median/10% price margin is unchanged. No new accuracy claim."
        ),
    }
    model_pairs = {(name, unit) for name, unit in pairs if name in FAMILIES}
    refs = modeled_references(inputs, model_pairs)
    modeled = {(r["data"]["canonical"], r["data"]["unit"]) for r in refs}
    fallback = []
    for name, unit in sorted(pairs - modeled):
        if not any(p.unit == unit and p.currency == "TWD" for p in ingredients[name].prices):
            fallback.append((name, unit))
    result = {
        "dry_run": dry_run,
        "category_references": len(refs),
        "fallback_dimensions_added": len(fallback),
        "fallback_policy": SOURCE,
        "fallback_rate": "30 TWD / 100 canonical units; unvalidated final placeholder",
        "source_observations_changed": 0,
        "existing_references_archived": 0,
    }
    if not dry_run:
        save_models(session, refs, OBSERVED_AT, replace_all=False)
        for name, unit in fallback:
            session.add(
                IngredientPrice(
                    ingredient=ingredients[name],
                    quantity=Decimal(100),
                    unit=unit,
                    estimated_price=Decimal(30),
                    currency="TWD",
                    source=SOURCE,
                    observed_at=OBSERVED_AT,
                )
            )
        session.flush()
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--expected-host")
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    url = get_settings().sqlalchemy_database_url
    check_development_target(url, args.expected_host)
    engine = engine_for_url(url)
    try:
        with Session(engine) as session, session.begin():
            result = promote_practical_prices(session, dry_run=not args.write)
        output = json.dumps(result, indent=2)
        if args.report:
            args.report.write_text(output + "\n", encoding="utf-8")
        print(output)
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
