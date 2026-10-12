"""Reproduce append-only activation, coverage and reachability in isolated SQLite."""

import argparse
import gzip
import hashlib
import json
import statistics
import time
from collections import Counter
from pathlib import Path

from sqlalchemy import create_engine, event, select
from sqlalchemy.orm import Session, joinedload

from app.core.database import Base
from app.core.recipe_quality import in_recipe_scope, recipe_quality
from app.data.promote_discovery_catalog import promote_discovery_catalog
from app.data.promote_quantity_estimates import promote_quantity_estimates
from app.models import DailyPriceReference, Ingredient, IngredientPrice, PriceObservation
from app.repositories.recipes import list_recipe_candidates
from app.schemas.constraints import MealSearchConstraints
from app.services.recommendations import recommend_from_candidates, recommend_meals
from research.phase1.snapshot import candidates, columns, encoded, load, model
from research.phase2.verify import memory

ROOT = Path(__file__).parent
DATA = ROOT.parent.parent / "app" / "data"
PANTRY = [
    "water",
    "salt",
    "black pepper",
    "cooking oil",
    "olive oil",
    "sugar",
    "garlic",
    "onion",
    "rice",
    "egg",
    "milk",
    "plain flour",
    "soy sauce",
    "butter",
]


def snapshot(session: Session, starting: dict) -> dict:
    recipes = list_recipe_candidates(session)
    ingredients = {i.id: i for i in session.scalars(select(Ingredient))}
    # Customer hydration intentionally filters archived daily prices. Audit the
    # actual stored rows instead of comparing a previously loaded relationship.
    prices = {}
    for price in session.scalars(
        select(IngredientPrice).options(
            joinedload(IngredientPrice.daily_reference), joinedload(IngredientPrice.observation)
        )
    ):
        prices.setdefault(price.ingredient_id, []).append(price)
    return {
        **{
            k: v
            for k, v in starting.items()
            if k not in {"recipes", "ingredients", "canonical_count"}
        },
        "environment": "isolated-catalog-expansion-audit",
        "canonical_count": len(ingredients),
        "ingredients": [
            {
                "ingredient": columns(i),
                "prices": [
                    {
                        "price": columns(p),
                        "daily": columns(p.daily_reference),
                        "observation": columns(p.observation),
                    }
                    for p in sorted(prices.get(i.id, []), key=lambda p: p.id)
                ],
            }
            for i in sorted(ingredients.values(), key=lambda i: i.id)
        ],
        "recipes": [
            {
                "recipe": columns(r),
                "import": columns(r.import_record),
                "tags": [columns(t) for t in sorted(r.tags, key=lambda t: t.name)],
                "lines": [columns(i) for i in sorted(r.ingredients, key=lambda i: i.ingredient_id)],
            }
            for r in sorted(recipes, key=lambda r: r.id)
        ],
    }


def run(*, semantic: bool = False) -> dict:
    starting, start_hash = load(ROOT / "catalog_start.json.gz")
    old = candidates(starting)
    old_ids = {r.id for r in old}
    bundle = json.loads(gzip.decompress((DATA / "expansion_catalog.json.gz").read_bytes()))
    engine = create_engine("sqlite://")
    statements = []
    event.listen(engine, "before_cursor_execute", lambda *args: statements.append(args[2]))
    Base.metadata.create_all(engine)
    try:
        with Session(engine) as session, session.begin():
            session.add_all(old)
            used_ids = {i.ingredient_id for r in old for i in r.ingredients}
            for row in starting["ingredients"]:
                if row["ingredient"]["id"] in used_ids:
                    continue
                ingredient = model(Ingredient, row["ingredient"])
                for entry in row["prices"]:
                    price = model(IngredientPrice, entry["price"])
                    if entry["daily"]:
                        price.daily_reference = model(DailyPriceReference, entry["daily"])
                    if entry["observation"]:
                        price.observation = model(PriceObservation, entry["observation"])
                    ingredient.prices.append(price)
                session.add(ingredient)
            session.flush()
            before = snapshot(session, starting)
            baseline_times = []
            for _ in range(3):
                t = time.perf_counter()
                recommend_meals(session, MealSearchConstraints(budget=None, recipe_scope="all"))
                baseline_times.append((time.perf_counter() - t) * 1000)
            dry = promote_discovery_catalog(session, bundle=bundle)
            promoted = promote_discovery_catalog(session, dry_run=False, bundle=bundle)
            session.flush()
            quantities = promote_quantity_estimates(session, dry_run=False)
            session.flush()
            repeated = promote_discovery_catalog(session, dry_run=False, bundle=bundle)
            repeat_quantities = promote_quantity_estimates(session)
            after = snapshot(session, starting)
            # Source, method, metadata, quantities and every price record of the
            # existing catalog must survive the exact same production importer.
            assert before["recipes"] == [
                r for r in after["recipes"] if r["recipe"]["id"] in old_ids
            ]
            old_ingredients = {r["ingredient"]["id"] for r in before["ingredients"]}
            assert before["ingredients"] == [
                r for r in after["ingredients"] if r["ingredient"]["id"] in old_ingredients
            ]
            assert repeated["recipes_added"] == repeat_quantities["recipes_updated"] == 0
            raw = json.dumps(
                after, default=encoded, sort_keys=True, separators=(",", ":"), ensure_ascii=False
            ).encode()
            (ROOT / "catalog_expanded.json.gz").write_bytes(gzip.compress(raw, mtime=0))
            recipes = list_recipe_candidates(session)
            categories = Counter(recipe_quality(r)["category"] for r in recipes)
            coverage = []
            for label, pantry in (("empty", []), ("staples", PANTRY)):
                for scope in ("all", "meals"):
                    for budget in (None, 0, 100, 300, 600):
                        constraints = MealSearchConstraints(
                            budget=budget,
                            available_ingredients=pantry,
                            recipe_scope=scope,
                            limit=100,
                        )
                        response = recommend_from_candidates(recipes, constraints)
                        new_ids = set()
                        for offset in range(0, response.total_feasible, 100):
                            page = recommend_from_candidates(
                                recipes, constraints.model_copy(update={"offset": offset})
                            )
                            new_ids.update(
                                r.id for r in page.recommendations if r.id not in old_ids
                            )
                        coverage.append(
                            {
                                "pantry": label,
                                "scope": scope,
                                "budget": budget,
                                "feasible": response.total_feasible,
                                "new_feasible": len(new_ids),
                                "excluded": response.discovery.excluded,
                            }
                        )
            constraints = MealSearchConstraints(
                budget=None,
                recipe_scope="all",
                limit=100,
                craving="crispy chicken" if semantic else "",
            )
            ids, revisions, statuses = [], set(), set()
            before_model = memory()
            cold_start = time.perf_counter()
            cold_ms = None
            for offset in range(0, sum(v for k, v in categories.items() if k != "incomplete"), 100):
                page = recommend_meals(session, constraints.model_copy(update={"offset": offset}))
                ids.extend(r.id for r in page.recommendations)
                revisions.add(page.catalog_revision)
                statuses.add(page.craving_status)
                if cold_ms is None:
                    cold_ms = round((time.perf_counter() - cold_start) * 1000, 2)
            eligible_ids = {r.id for r in recipes if in_recipe_scope(r, "all")}
            assert len(ids) == len(set(ids)) and set(ids) == eligible_ids and len(revisions) == 1
            if semantic:
                assert statuses == {"semantic"}
            # Timing includes DB hydration, filtering, serialization/revision and
            # optional complete-set ranking; query vectors warmed before repeats.
            performance = {}
            for scope in ("meals", "all"):
                timings, query_counts = [], []
                request = constraints.model_copy(update={"recipe_scope": scope})
                for _ in range(7):
                    statements.clear()
                    t = time.perf_counter()
                    page = recommend_meals(session, request)
                    timings.append((time.perf_counter() - t) * 1000)
                    query_counts.append(len(statements))
                performance[scope] = {
                    "median_ms": round(statistics.median(timings), 2),
                    "max_ms": round(max(timings), 2),
                    "sql_queries": sorted(set(query_counts)),
                    "response_bytes_100": len(page.model_dump_json().encode()),
                }
            return {
                "policy": "catalog-expansion-audit-v1",
                "starting_snapshot_sha256": start_hash,
                "expanded_snapshot_sha256": hashlib.sha256(raw).hexdigest(),
                "starting_browseable": 303,
                "starting_meals": 95,
                "active": len(recipes),
                "browseable": len(eligible_ids),
                "target": 700,
                "categories": dict(sorted(categories.items())),
                "meals": categories["main"] + categories["breakfast"],
                "canonical_start": starting["canonical_count"],
                "canonical_final": after["canonical_count"],
                "dry_run": dry,
                "promotion": promoted,
                "quantity_models": quantities,
                "idempotent_repeat": repeated,
                "existing_records_preserved": True,
                "coverage": coverage,
                "reachable_unique_ids": len(ids),
                "visible_pages": (len(ids) + 4) // 5,
                "backend_batches": (len(ids) + 99) // 100,
                "craving_statuses": sorted(statuses),
                "performance": performance,
                "memory_before_first_rank": before_model,
                "memory_after_rank": memory(),
                "cold_first_request_ms": cold_ms,
                "baseline_all_median_ms": round(statistics.median(baseline_times), 2),
                "performance_environment": (
                    "Local Windows Python 3.11, isolated SQLite, CPU; "
                    "not Railway or physical Android"
                ),
            }
    finally:
        engine.dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--semantic", action="store_true")
    args = parser.parse_args()
    result = run(semantic=args.semantic)
    (ROOT / "audit.json").write_text(json.dumps(result, indent=2) + "\n", "utf-8")
    print(json.dumps({k: v for k, v in result.items() if k not in {"coverage"}}, indent=2))
