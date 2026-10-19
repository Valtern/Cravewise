"""Replay the real addition in isolated SQLite and freeze its public snapshot."""

import argparse
import collections
import gzip
import json
import time
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session

from app.core.database import Base
from app.core.recipe_quality import recipe_quality
from app.data.promote_discovery_catalog import load_bundle, promote_discovery_catalog
from app.models import Ingredient, IngredientPrice
from app.repositories.recipes import list_recipe_candidates
from app.schemas.constraints import MealSearchConstraints
from app.services.recommendations import recommend_from_candidates
from research.phase1.snapshot import candidates, columns, encoded, load, model


def audit(before: Path, expanded: Path, output: Path):
    source, source_hash = load(before)
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    hydrated = candidates(source)
    used = {line.ingredient.id for r in hydrated for line in r.ingredients}
    with Session(engine) as session, session.begin():
        session.add_all(hydrated)
        session.add_all(
            model(Ingredient, r["ingredient"])
            for r in source["ingredients"]
            if r["ingredient"]["id"] not in used
        )
        session.flush()
        preserved = {r.id: (r.name, r.instructions, r.import_record.content_hash) for r in hydrated}
        prices_before = session.scalar(select(func.count()).select_from(IngredientPrice))
        bundle = load_bundle("asian")
        result = promote_discovery_catalog(session, bundle=bundle, dry_run=False)
        assert result["recipes_added"] == len(bundle["recipes"])
        assert (
            promote_discovery_catalog(session, bundle=bundle, dry_run=False)["recipes_added"] == 0
        )
        assert prices_before == session.scalar(select(func.count()).select_from(IngredientPrice))
        assert preserved == {
            r.id: (r.name, r.instructions, r.import_record.content_hash) for r in hydrated
        }
        recipes = list_recipe_candidates(session)
        capture = datetime.fromisoformat(source["captured_at"])

        class Frozen(datetime):
            @classmethod
            def now(cls, tz=None):
                return capture.astimezone(tz) if tz else capture.replace(tzinfo=None)

        added_ids = {r.id for r in recipes} - set(preserved)
        scenarios = []
        pantry = ["water", "salt", "sugar", "cooking oil", "soy sauce", "garlic", "rice", "egg"]
        with patch("app.services.recommendations.datetime", Frozen):
            for budget in (None, 50, 100, 200, 300):
                for stock in ([], pantry):
                    constraints = MealSearchConstraints(
                        budget=budget, recipe_scope="all", available_ingredients=stock, limit=100
                    )
                    start = time.perf_counter()
                    page = recommend_from_candidates(recipes, constraints)
                    ids = []
                    for offset in range(0, page.total_feasible, 100):
                        batch = recommend_from_candidates(
                            recipes, constraints.model_copy(update={"offset": offset})
                        )
                        ids.extend(r.id for r in batch.recommendations)
                    assert len(ids) == len(set(ids)) == page.total_feasible
                    scenarios.append(
                        {
                            "budget": budget,
                            "staple_pantry": bool(stock),
                            "feasible": len(ids),
                            "new_asian_feasible": len(set(ids) & added_ids),
                            "excluded": page.discovery.excluded,
                            "traversal_ms": round((time.perf_counter() - start) * 1000, 2),
                        }
                    )
        all_ingredients = list(session.scalars(select(Ingredient).order_by(Ingredient.id)))
        data = {
            **source,
            "environment": "isolated-reviewed-asian-replay",
            "recipes": [
                {
                    "recipe": columns(r),
                    "import": columns(r.import_record),
                    "tags": [columns(t) for t in r.tags],
                    "lines": [columns(line) for line in r.ingredients],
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
                for i in all_ingredients
            ],
            "canonical_count": len(all_ingredients),
        }
        expanded.write_bytes(
            gzip.compress(
                json.dumps(data, default=encoded, sort_keys=True, ensure_ascii=False).encode(),
                mtime=0,
            )
        )
        distribution = collections.Counter(
            (recipe_quality(r) or {}).get("category", "unreviewed") for r in recipes
        )
        report = {
            "policy": "isolated-asian-replay-v1",
            "baseline_snapshot_sha256": source_hash,
            "recipes_before": len(hydrated),
            "recipes_after": len(recipes),
            "browseable_after": sum(n for kind, n in distribution.items() if kind != "incomplete"),
            "categories": dict(distribution),
            "ingredients_after": len(all_ingredients),
            "new_recipes": len(added_ids),
            "existing_recipes_preserved": True,
            "existing_prices_preserved": True,
            "idempotent": True,
            "scenarios": scenarios,
            "limitations": (
                "Local isolated CPU traversal, not Railway HTTP or physical Android. "
                "No new price evidence or inferred diet absence labels."
            ),
        }
        output.write_text(json.dumps(report, indent=2) + "\n", "utf-8")
        print(json.dumps({k: v for k, v in report.items() if k != "scenarios"}))
    engine.dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--before", type=Path, required=True)
    parser.add_argument("--expanded", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    audit(args.before, args.expanded, args.output)
