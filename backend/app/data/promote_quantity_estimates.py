"""Offline, guarded development promotion of household estimates; dry-run by default."""

import argparse
import json
from pathlib import Path

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import engine_for_url
from app.core.quantity_estimates import checksum, usable_quantity_estimate
from app.data.promote_evidence_repairs import MANIFEST
from app.data.quantity_model import INPUT_HASH, build_quantity_estimate
from app.data.seed_catalog import check_development_target
from app.repositories.recipes import list_recipe_candidates


def promote_quantity_estimates(
    session: Session, *, dry_run: bool = True, recipe_ids=None, repaired_lines=frozenset()
) -> dict:
    plans = []
    model_count = 0
    evidence_hash = (
        checksum(json.loads(MANIFEST.read_text(encoding="utf-8"))) if MANIFEST.is_file() else None
    )
    with session.no_autoflush:
        for recipe in list_recipe_candidates(session):
            if recipe_ids is not None and recipe.id not in recipe_ids:
                continue
            if not recipe.import_record:
                continue
            estimates = {}
            for item in recipe.ingredients:
                name = item.ingredient.normalized_name
                if item.quantity is not None and (recipe.id, item.ingredient_id) in repaired_lines:
                    previous = recipe.import_record.data.get("quantity_estimates", {}).get(name)
                    if previous is not None:
                        estimates[name] = previous
                    continue
                previous = usable_quantity_estimate(item)
                if previous and previous["input_hash"] == evidence_hash:
                    payload = previous
                else:
                    payload = build_quantity_estimate(item)
                if payload:
                    if usable_quantity_estimate(item, candidate=payload) != payload:
                        raise ValueError("Generated quantity estimate failed validation")
                    estimates[name] = payload
            model_count += len(estimates)
            row = recipe.import_record
            if estimates != row.data.get("quantity_estimates", {}):
                plans.append((row, estimates))
    if not dry_run:
        for row, estimates in plans:
            row.data = row.data | {"quantity_estimates": estimates}
    return {
        "dry_run": dry_run,
        "input_hash": INPUT_HASH,
        "recipes_updated": len(plans),
        "quantity_estimates": model_count,
        "authored_quantities_changed": 0,
        "source_hashes_changed": 0,
        "prices_changed": 0,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--expected-host")
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    engine = None
    try:
        url = get_settings().sqlalchemy_database_url
        if not url:
            raise ValueError("Configure the existing development database")
        check_development_target(url, args.expected_host)
        engine = engine_for_url(url)
        with Session(engine) as session, session.begin():
            result = promote_quantity_estimates(session, dry_run=not args.write)
        output = json.dumps(result, indent=2)
        if args.report:
            args.report.write_text(output + "\n", encoding="utf-8")
        print(output)
    except (OSError, ValueError) as error:
        parser.exit(1, f"Quantity activation failed: {error}\n")
    except SQLAlchemyError:
        parser.exit(1, "Quantity activation failed: database operation rolled back\n")
    finally:
        if engine:
            engine.dispose()


if __name__ == "__main__":
    main()
