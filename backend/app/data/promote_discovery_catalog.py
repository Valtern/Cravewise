"""Append the pinned reviewed discovery bundle to development; no prices or existing edits."""

import argparse
import gzip
import json
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import engine_for_url
from app.data.ingestion.mappings import DISCOVERY_CATALOG, PRACTICAL_CATALOG
from app.data.ingestion.storage import Promotion, promote, stage_batch
from app.data.promote_reviewed_catalog import reviewed_selection
from app.data.recipe_quality import review_for
from app.data.seed_catalog import check_development_target
from app.models import ImportedRecipe, Ingredient


def load_bundle(name: str) -> dict:
    """Load only an explicitly selected offline bundle, never during API startup."""
    if name in {"expansion", "asian"}:
        if name == "asian" and not all(
            Path(__file__).with_name(filename).is_file()
            for filename in ("asian_ingredients.json", "asian_quality_reviews.json")
        ):
            raise ValueError(
                "Asian activation requires asian_ingredients.json and asian_quality_reviews.json"
            )
        bundle = json.loads(
            gzip.decompress(Path(__file__).with_name(f"{name}_catalog.json.gz").read_bytes())
        )
        if name == "asian" and any(review_for(row["data"]) is None for row in bundle["recipes"]):
            raise ValueError("Asian activation requires a pinned quality review for every recipe")
        return bundle
    if name in {"professional", "everyday"}:
        bundle = json.loads(Path(__file__).with_name(f"{name}_catalog.json").read_text("utf-8"))
        if name == "everyday" and any(review_for(row["data"]) is None for row in bundle["recipes"]):
            raise ValueError(
                "Everyday activation requires a pinned quality review for every recipe"
            )
        return bundle
    return {"discovery": DISCOVERY_CATALOG, "practical": PRACTICAL_CATALOG}[name]


def promote_discovery_catalog(
    session: Session, *, dry_run: bool = True, bundle: dict | None = None
) -> dict:
    # Validate every hash, food identity, rights/restriction review and nullable
    # quantity locally before any target mutation. No discovery runs on startup.
    bundle = DISCOVERY_CATALOG if bundle is None else bundle
    batch, selection = reviewed_selection(bundle["recipes"])
    existing = {(r.source, r.external_id): r for r in session.scalars(select(ImportedRecipe))}
    for data in batch.recipes:
        row = existing.get((data["source"], data["external_id"]))
        if row and row.content_hash != data["content_hash"]:
            raise ValueError("Existing import differs from pinned discovery revision")
        if row and row.recipe_id and not row.recipe.is_active:
            raise ValueError("Existing recipe is inactive; separate re-curation required")
    promote(
        session,
        Promotion(recipes=[r for r in selection.recipes if (r.source, r.external_id) in existing]),
    )
    ingredients = {i.normalized_name for i in session.scalars(select(Ingredient))}
    used = {i["canonical"] for r in batch.recipes for i in r["ingredients"]}
    result = {
        "policy": bundle["policy"],
        "dry_run": dry_run,
        "recipes_added": sum(
            not (row := existing.get((r.source, r.external_id))) or not row.recipe_id
            for r in selection.recipes
        ),
        "ingredients_added": len(used - ingredients),
        "prices_added": 0,
        "existing_recipes_changed": 0,
    }
    if not dry_run:
        stage_batch(session, batch, dry_run=False)
        session.flush()
        promote(session, selection, dry_run=False)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--expected-host")
    parser.add_argument("--report", type=Path)
    parser.add_argument(
        "--bundle",
        choices=["discovery", "practical", "professional", "expansion", "asian", "everyday"],
        default="discovery",
    )
    args = parser.parse_args()
    engine = None
    try:
        bundle = load_bundle(args.bundle)
        url = get_settings().sqlalchemy_database_url
        if not url:
            raise ValueError("Configure the existing development database")
        check_development_target(url, args.expected_host)
        engine = engine_for_url(url)
        with Session(engine) as session, session.begin():
            result = promote_discovery_catalog(
                session,
                dry_run=not args.write,
                bundle=bundle,
            )
        output = json.dumps(result, indent=2)
        if args.report:
            args.report.write_text(output + "\n", encoding="utf-8")
        print(output)
    except (OSError, ValueError) as error:
        parser.exit(1, f"Discovery activation failed: {error}\n")
    except SQLAlchemyError:
        parser.exit(1, "Discovery activation failed: database operation rolled back\n")
    finally:
        if engine:
            engine.dispose()


if __name__ == "__main__":
    main()
