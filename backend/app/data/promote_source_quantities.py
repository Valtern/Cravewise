"""Apply conservative source-exact SI quantities to existing reviewed recipes."""

import argparse
import json
import re
from decimal import Decimal

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import engine_for_url
from app.data.ingestion.parsers import digest
from app.data.seed_catalog import check_development_target
from app.repositories.recipes import list_recipe_candidates

POLICY = "source-exact-si-v1"


def source_quantity(measure: str, unit: str) -> Decimal | None:
    # Only a single explicit SI amount, without ranges, alternatives or allocations.
    if re.search(r"[();/*×]|\b(?:or|to|divided|approximately|about)\b", measure, re.I):
        return None
    match = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*(kg|g|ml|l)\b\s+[^\d]+", measure, re.I)
    if not match:
        return None
    amount, source_unit = Decimal(match[1]), match[2].lower()
    dimension, factor = {"g": ("g", 1), "kg": ("g", 1000), "ml": ("ml", 1), "l": ("ml", 1000)}[
        source_unit
    ]
    value = amount * factor
    if unit != dimension or not 0 < value < 1000000000 or value != value.quantize(Decimal(".001")):
        return None
    return value


def promote_source_quantities(session: Session, *, dry_run: bool = True) -> dict:
    plan = []
    for recipe in list_recipe_candidates(session):
        row = recipe.import_record
        if not row or row.data.get("content_hash") != row.content_hash:
            continue
        operational = {
            "content_hash",
            "curation",
            "quality_review",
            "quantity_estimates",
            "source_quantity_repairs",
        }
        if digest({k: v for k, v in row.data.items() if k not in operational}) != row.content_hash:
            continue
        source = row.data.get("ingredients", [])
        for item in recipe.ingredients:
            name = item.ingredient.normalized_name
            occurrences = [part for part in source if part.get("canonical") == name]
            if item.quantity is not None or len(occurrences) != 1:
                continue
            part = occurrences[0]
            if (
                part.get("quantity") is not None
                or part.get("source_occurrences")
                or part.get("quantity_requires_manual_review")
                or part.get("source_measure") != item.source_measure
                or part.get("unit") != item.unit
            ):
                continue
            value = source_quantity(item.source_measure or "", item.unit)
            if value is not None:
                plan.append((row, item, value))
    if not dry_run:
        for row, item, value in plan:
            corrections = dict(row.data.get("source_quantity_repairs", {}))
            corrections[item.ingredient.normalized_name] = {
                "policy": POLICY,
                "source_hash": row.content_hash,
                "source_measure": item.source_measure,
                "quantity": str(value),
                "unit": item.unit,
            }
            row.data = {**row.data, "source_quantity_repairs": corrections}
            item.quantity = value
    return {
        "policy": POLICY,
        "dry_run": dry_run,
        "quantities_repaired": len(plan),
        "recipes_updated": len({row.id for row, _, _ in plan}),
        "prices_changed": 0,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--expected-host")
    args = parser.parse_args()
    engine = None
    try:
        url = get_settings().sqlalchemy_database_url
        if not url:
            raise ValueError("Configure the development database")
        check_development_target(url, args.expected_host)
        engine = engine_for_url(url)
        with Session(engine) as session, session.begin():
            result = promote_source_quantities(session, dry_run=not args.write)
        print(json.dumps(result, indent=2))
    except (OSError, ValueError) as error:
        parser.exit(1, f"Source quantity activation failed: {error}\n")
    except SQLAlchemyError:
        parser.exit(1, "Source quantity activation failed: transaction rolled back\n")
    finally:
        if engine:
            engine.dispose()


if __name__ == "__main__":
    main()
