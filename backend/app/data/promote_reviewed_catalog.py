"""Explicit, offline, idempotent development catalog promotion; default is dry-run."""

import argparse
import json
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

from sqlalchemy import create_engine, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import Base, engine_for_url
from app.data.ingestion.mappings import REVIEWED_INGREDIENTS, REVIEWED_RECIPES
from app.data.ingestion.parsers import Batch, digest
from app.data.ingestion.storage import Promotion, promote, stage_batch
from app.data.seed_catalog import check_development_target
from app.models import ImportedRecipe, Ingredient, IngredientPrice

SOURCE = "CraveWise synthetic development catalog 0.4; placeholder, not a market quote"
OBSERVED_AT = datetime(2026, 10, 6, tzinfo=UTC)


def reviewed_selection(
    records: list[dict] | None = None, *, canonical_additions: dict | None = None
) -> tuple[Batch, Promotion]:
    records = REVIEWED_RECIPES["recipes"] if records is None else records
    for row in records:
        data = row["data"]
        if digest({k: v for k, v in data.items() if k != "content_hash"}) != data["content_hash"]:
            raise ValueError("Pinned recipe content no longer matches the reviewed hash")
    batch = Batch([row["data"] for row in records], [], {})
    selection = Promotion(recipes=[row["review"] for row in records])
    # Reuse the normal promotion validator before touching the target DB. This
    # disposable local schema is neither a shared migration nor startup seeding.
    engine = create_engine("sqlite://")
    try:
        Base.metadata.create_all(engine)
        with Session(engine) as session, session.begin():
            stage_batch(session, batch, dry_run=False)
            session.flush()
            promote(session, selection, canonical_additions=canonical_additions)
    finally:
        engine.dispose()
    return batch, selection


def promote_reviewed_catalog(session: Session, *, dry_run: bool = True) -> dict:
    """Validate first, append missing identities/prices/recipes, never overwrite.

    Newly accepted foods receive explicit demonstration fallback prices (30 TWD
    per 100 g, dark chocolate 50, silken tofu 20). These are synthetic placeholders,
    not researched market estimates. Daily sync can replace them with official
    evidence only for compatible already-active identities.
    """
    batch, selection = reviewed_selection()
    additions = REVIEWED_INGREDIENTS + REVIEWED_RECIPES["new_ingredients"]
    if len({item["name"] for item in additions}) != len(additions):
        raise ValueError("Duplicate reviewed canonical identity")
    ingredients = {i.normalized_name: i for i in session.scalars(select(Ingredient))}
    existing = {(r.source, r.external_id): r for r in session.scalars(select(ImportedRecipe))}
    for record in batch.recipes:
        row = existing.get((record["source"], record["external_id"]))
        if row and row.content_hash != record["content_hash"]:
            raise ValueError("Staged recipe differs from pinned reviewed revision")
        if (
            row
            and row.recipe_id
            and row.data.get("curation")
            != next(
                review.model_dump()
                for review in selection.recipes
                if review.external_id == row.external_id and review.source == row.source
            )
        ):
            raise ValueError("Promoted recipe review differs; no automatic overwrite")
    promote(
        session,
        Promotion(recipes=[r for r in selection.recipes if (r.source, r.external_id) in existing]),
    )
    planned_prices = []
    for item in additions:
        row = ingredients.get(item["name"])
        owned = [p for p in row.prices if p.source == SOURCE] if row else []
        amount = Decimal({"dark chocolate": "50", "silken tofu": "20"}.get(item["name"], "30"))
        if len(owned) > 1 or any(
            p.unit != item["unit"]
            or p.quantity != 100
            or p.estimated_price != amount
            or p.currency != "TWD"
            or p.observed_at.replace(tzinfo=UTC) != OBSERVED_AT
            for p in owned
        ):
            raise ValueError("Existing catalog-owned placeholder price differs")
        if not owned:
            planned_prices.append((item, amount))
    result = {
        "dry_run": dry_run,
        "ingredients_added": sum(item["name"] not in ingredients for item in additions),
        "synthetic_prices_added": len(planned_prices),
        "recipes_added": sum(
            not (row := existing.get((r.source, r.external_id))) or not row.recipe_id
            for r in selection.recipes
        ),
        "reviewed_recipe_count": len(selection.recipes),
        "quarantined_candidate_count": REVIEWED_RECIPES["audit"]["quarantined"],
        "synthetic_price_policy": SOURCE,
    }
    if dry_run:
        return result
    for item in additions:
        if item["name"] not in ingredients:
            row = Ingredient(name=item["name"], normalized_name=item["name"])
            session.add(row)
            ingredients[item["name"]] = row
    session.flush()
    for item, amount in planned_prices:
        session.add(
            IngredientPrice(
                ingredient=ingredients[item["name"]],
                quantity=Decimal(100),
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
            result = promote_reviewed_catalog(session, dry_run=not args.write)
        output = json.dumps(result, indent=2)
        if args.report:
            args.report.write_text(output + "\n", encoding="utf-8")
        print(output)
    except (OSError, ValueError) as error:
        parser.exit(1, f"Catalog promotion failed: {error}\n")
    except SQLAlchemyError:
        parser.exit(1, "Catalog promotion failed: database operation rolled back\n")
    finally:
        if engine:
            engine.dispose()


if __name__ == "__main__":
    main()
