"""Explicit protected development activation of the pinned real catalog; dry-run by default."""

import argparse
import json
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import engine_for_url
from app.data.ingestion.mappings import REAL_CATALOG
from app.data.ingestion.storage import Promotion, promote, stage_batch
from app.data.promote_reviewed_catalog import reviewed_selection
from app.data.seed_catalog import SOURCE as FIXTURE_SOURCE
from app.data.seed_catalog import check_development_target
from app.models import ImportedRecipe, Ingredient, IngredientPrice, Recipe

SOURCE = "CraveWise synthetic development catalog 0.5; placeholder, not a market quote"
OBSERVED_AT = datetime(2026, 10, 6, tzinfo=UTC)


def promote_real_catalog(session: Session, *, dry_run: bool = True) -> dict:
    """Reuse staging/rights/quantity validation, then atomically append and retire fixtures.

    Owned demonstration prices are 30 TWD per 100 g/ml, or 10 TWD per piece.
    They are deliberately synthetic, never researched market prices. Source-only
    quantities still require pantry coverage and cannot use these placeholders.
    """
    batch, selection = reviewed_selection(REAL_CATALOG["recipes"])
    additions = REAL_CATALOG["new_ingredients"]
    if len({i["name"] for i in additions}) != len(additions):
        raise ValueError("Duplicate reviewed canonical identity")
    ingredients = {i.normalized_name: i for i in session.scalars(select(Ingredient))}
    existing = {(r.source, r.external_id): r for r in session.scalars(select(ImportedRecipe))}
    for data in batch.recipes:
        row = existing.get((data["source"], data["external_id"]))
        if row and row.content_hash != data["content_hash"]:
            raise ValueError("Staged recipe differs from pinned reviewed revision")
        if row and row.recipe_id and not row.recipe.is_active:
            raise ValueError("Existing reviewed recipe is inactive; explicit re-curation required")
    promote(
        session,
        Promotion(recipes=[r for r in selection.recipes if (r.source, r.external_id) in existing]),
    )
    prices = []
    for item in additions:
        ingredient = ingredients.get(item["name"])
        owned = [p for p in ingredient.prices if p.source == SOURCE] if ingredient else []
        quantity, amount = (
            (Decimal(1), Decimal(10)) if item["unit"] == "piece" else (Decimal(100), Decimal(30))
        )
        if len(owned) > 1 or any(
            p.quantity != quantity
            or p.unit != item["unit"]
            or p.estimated_price != amount
            or p.currency != "TWD"
            or p.observed_at.replace(tzinfo=UTC) != OBSERVED_AT
            for p in owned
        ):
            raise ValueError("Existing catalog-owned placeholder differs; no automatic overwrite")
        if not owned:
            prices.append((item, quantity, amount))
    fixtures = list(
        session.scalars(
            select(Recipe).where(Recipe.source == FIXTURE_SOURCE, Recipe.is_active.is_(True))
        )
    )
    result = {
        "dry_run": dry_run,
        "policy": REAL_CATALOG["policy"],
        "ingredients_added": sum(i["name"] not in ingredients for i in additions),
        "synthetic_prices_added": len(prices),
        "recipes_added": sum(
            not (row := existing.get((r.source, r.external_id))) or not row.recipe_id
            for r in selection.recipes
        ),
        "synthetic_recipes_retired": len(fixtures),
        "reviewed_real_recipe_count": len(selection.recipes),
        "fixture_policy": "Fixture rows become inactive; source and CI fixture files retained.",
        "synthetic_price_policy": SOURCE,
    }
    if dry_run:
        return result
    for item in additions:
        if item["name"] not in ingredients:
            ingredients[item["name"]] = Ingredient(name=item["name"], normalized_name=item["name"])
            session.add(ingredients[item["name"]])
    session.flush()
    for item, quantity, amount in prices:
        session.add(
            IngredientPrice(
                ingredient=ingredients[item["name"]],
                quantity=quantity,
                unit=item["unit"],
                estimated_price=amount,
                currency="TWD",
                source=SOURCE,
                observed_at=OBSERVED_AT,
            )
        )
    stage_batch(session, batch, dry_run=False)
    session.flush()
    promote(session, selection, dry_run=False)
    for recipe in fixtures:
        recipe.is_active = False
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--expected-host", help="Verified development database endpoint")
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    engine = None
    try:
        url = get_settings().sqlalchemy_database_url
        if not url:
            raise ValueError("Configure an existing development database")
        check_development_target(url, args.expected_host)
        engine = engine_for_url(url)
        with Session(engine) as session, session.begin():
            result = promote_real_catalog(session, dry_run=not args.write)
        output = json.dumps(result, indent=2)
        if args.report:
            args.report.write_text(output + "\n", encoding="utf-8")
        print(output)
    except (OSError, ValueError) as error:
        parser.exit(1, f"Catalog activation failed: {error}\n")
    except SQLAlchemyError:
        parser.exit(1, "Catalog activation failed: database operation rolled back\n")
    finally:
        if engine:
            engine.dispose()


if __name__ == "__main__":
    main()
