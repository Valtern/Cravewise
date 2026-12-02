"""Replay the admitted everyday sources onto an existing public catalog in SQLite."""

import argparse
import gzip
import json
from collections import Counter
from pathlib import Path

from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session

from app.core.database import Base
from app.data.promote_culinary_catalog import load_bundle, promote_everyday_sources
from app.models import Ingredient, IngredientPrice
from app.repositories.recipes import list_recipe_candidates
from research.phase1.snapshot import candidates, columns, encoded, load, model


def recipe_record(recipe):
    return {
        "recipe": columns(recipe),
        "import": columns(recipe.import_record),
        "tags": [columns(tag) for tag in sorted(recipe.tags, key=lambda tag: tag.name)],
        "lines": [
            columns(line)
            for line in sorted(recipe.ingredients, key=lambda line: line.ingredient_id)
        ],
    }


def replay(baseline, bundle):
    engine = create_engine("sqlite://")
    try:
        Base.metadata.create_all(engine)
        with Session(engine) as session, session.begin():
            recipes = candidates(baseline)
            used = {line.ingredient_id for recipe in recipes for line in recipe.ingredients}
            session.add_all(recipes)
            session.add_all(
                model(Ingredient, row["ingredient"])
                for row in baseline["ingredients"]
                if row["ingredient"]["id"] not in used
            )
            session.flush()
            old_price_count = session.scalar(select(func.count()).select_from(IngredientPrice))
            before = {recipe.id: recipe_record(recipe) for recipe in recipes}
            dry_run = promote_everyday_sources(session, bundle)
            added = promote_everyday_sources(session, bundle, dry_run=False)
            retry = promote_everyday_sources(session, bundle, dry_run=False)
            assert dry_run["recipes_added"] == added["recipes_added"] == len(bundle["recipes"])
            assert retry["recipes_added"] == 0
            assert (
                session.scalar(select(func.count()).select_from(IngredientPrice)) == old_price_count
            )
            actual = {
                recipe.id: recipe_record(recipe) for recipe in list_recipe_candidates(session)
            }
            assert all(actual[recipe_id] == record for recipe_id, record in before.items())
            appended = [actual[key] for key in sorted(actual.keys() - before.keys())]
            assert len(appended) == len(bundle["recipes"])
            assert [row["import"]["external_id"] for row in appended] == [
                row["data"]["external_id"] for row in bundle["recipes"]
            ]
            assert all(line["quantity"] is not None for row in appended for line in row["lines"])
            ingredient_ids = {row["ingredient"]["id"] for row in baseline["ingredients"]}
            new_ingredients = [
                {"ingredient": columns(row), "prices": []}
                for row in session.scalars(select(Ingredient).order_by(Ingredient.id))
                if row.id not in ingredient_ids
            ]
            snapshot = {
                **baseline,
                "environment": "isolated-everyday-source-coverage-replay",
                "recipes": baseline["recipes"] + appended,
                "ingredients": baseline["ingredients"] + new_ingredients,
                "canonical_count": baseline["canonical_count"] + len(new_ingredients),
            }
            return snapshot, {
                "baseline_recipes": len(recipes),
                "replay_recipes": len(snapshot["recipes"]),
                "added": added,
                "repeat_added": retry["recipes_added"],
                "existing_recipes_preserved": True,
                "existing_prices_preserved": True,
                "categories": dict(
                    Counter(row["quality"]["category"] for row in bundle["recipes"])
                ),
            }
    finally:
        engine.dispose()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    baseline, source_hash = load(args.baseline)
    snapshot, report = replay(baseline, load_bundle())
    raw = json.dumps(snapshot, default=encoded, sort_keys=True, ensure_ascii=False).encode()
    temporary = args.output.with_suffix(".tmp")
    temporary.write_bytes(gzip.compress(raw, mtime=0))
    temporary.replace(args.output)
    print(json.dumps({"baseline_sha256": source_hash, **report}, indent=2))


if __name__ == "__main__":
    main()
