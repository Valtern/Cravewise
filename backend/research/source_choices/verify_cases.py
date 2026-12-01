"""Verify original-title retrieval and both optional choices on the frozen catalog."""

import json
import re
import time
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

from app.schemas.constraints import MealSearchConstraints
from app.services import search
from app.services.source_evidence import source_text
from app.services.source_titles import source_title_ids
from research.cpu_distillation.data import read, write
from research.known_item.dataset import frozen_catalog
from research.source_choices import choice, named

ROOT = Path(__file__).parent


def gaps(recipes, ids):
    pineapple = []
    pizza = []
    both = []
    for rid in ids:
        recipe = recipes[rid]
        labels = [line.ingredient.normalized_name for line in recipe.ingredients]
        fruit = any("pineapple" in label for label in labels)
        prep = source_text(recipe).partition("\nPreparation:\n")[2]
        article = f"{recipe.name} {prep}".casefold()
        base = any(
            token in article
            for token in ("pizza", "flatbread", "pizzetta", "pizzas", "披萨", "피자")
        )
        if fruit:
            pineapple.append([rid, recipe.name])
        if base:
            pizza.append([rid, recipe.name])
        if (
            fruit
            or any(word in article for word in ("pineapple", "ananas", "菠萝", "鳳梨", "파인애플"))
        ) and base:
            both.append([rid, recipe.name])
    return {
        "eligible": len(ids),
        "pineapple_ingredient": pineapple,
        "pizza_source_candidates": pizza,
        "intersection": both,
    }


def run():
    snapshot, sha, recipes, ids = frozen_catalog()
    allowed = set(ids)
    eligible = [recipes[i] for i in ids]
    now = datetime.fromisoformat(snapshot["captured_at"])

    class Frozen(datetime):
        @classmethod
        def now(cls, tz=None):
            return now.astimezone(tz) if tz else now.replace(tzinfo=None)

    controls = read(ROOT.parent / "dish_stage/results.json.gz")["rows"]
    old_cases = [{"id": row["id"], "query": row["text"], "class": row["kind"]} for row in controls]
    pilot = read(ROOT.parent / "ground_truth/cases.json")["cases"]
    pilot_cases = [{"id": x["id"], "query": x["text"], "class": "pilot"} for x in pilot]
    rows = read(ROOT / "fresh.json") + read(ROOT / "named-cases.json") + old_cases + pilot_cases
    items = [
        {
            "id": rec.id,
            "name": rec.name,
            "ingredients": [
                ("Optional: " if line.is_optional else "") + line.ingredient.normalized_name
                for line in rec.ingredients
            ],
            "instructions": re.sub(
                r"(?m)^\s*\d+[.)]\s+", "", source_text(rec).partition("\nPreparation:\n")[2]
            ),
        }
        for rec in eligible
    ]
    menu = {named.name_key(rec.name): rec.id for rec in eligible}
    ask = []
    for row in rows:
        q = row["query"]
        start = time.perf_counter()
        pair = named.discover(q, eligible)
        named_ms = 1000 * (time.perf_counter() - start)
        start = time.perf_counter()
        result = choice.discover(q, items)
        strict_ms = 1000 * (time.perf_counter() - start)
        opt = row.get("options", [])
        ask.append(
            {
                "id": row["id"],
                "query": q,
                "named_pair": [v.recipe_id for v in pair] if pair else [],
                "strict_pair": [v.recipe_id for v in result.clarification.options]
                if result.clarification
                else [],
                "independent_option_exact_title_ids": [
                    menu.get(named.name_key(str(label))) for label in opt
                ],
                "named_ms": round(named_ms, 4),
                "strict_ms": round(strict_ms, 4),
            }
        )

    # Inspect every native source record independently of the shipping name manifest.
    records = {}
    for obj in snapshot["recipes"]:
        imp = obj.get("import") or {}
        original = imp.get("data", {}).get("original_source", {})
        title = original.get("name_original") or original.get("native_name")
        if title and obj["recipe"]["id"] in allowed:
            records.setdefault(title, []).append(obj["recipe"]["id"])
    native = []
    with (
        patch("app.services.recommendations.datetime", Frozen),
        patch.object(search.get_settings(), "experimental_search_enabled", True),
    ):
        for title, target in records.items():
            constraints = MealSearchConstraints(budget=None, recipe_scope="all", craving=title)
            constraints = constraints.model_copy(update={"limit": len(eligible)})
            start = time.perf_counter()
            baseline = search.recommend_from_candidates(recipes.values(), constraints)
            base_seconds = time.perf_counter() - start
            start = time.perf_counter()
            candidate = search.recommend_from_candidates(
                recipes.values(), constraints.model_copy(update={"search_mode": "experimental"})
            )
            exact_seconds = time.perf_counter() - start
            old = [x.id for x in baseline.recommendations]
            new = [x.id for x in candidate.recommendations]
            assert set(new) == allowed and len(new) == len(ids) and old == ids
            assert new == [x for x in old if x in target] + [x for x in old if x not in target]
            assert candidate.craving_status == "source_title"
            if len(native) % 20 == 0:
                print("Verified title", len(native) + 1, "of", len(records), flush=True)
            assert not source_title_ids(title + " without peanuts", eligible)
            assert not source_title_ids("想吃" + title + "但少油", eligible)
            assert not source_title_ids(title + " 말고", eligible)
            native.append(
                {
                    "query": title,
                    "source": recipes[target[0]].import_record.source,
                    "target": target,
                    "old_rank": min(old.index(x) + 1 for x in target),
                    "new_rank": min(new.index(x) + 1 for x in target),
                    "ordinary_seconds": round(base_seconds, 4),
                    "experimental_seconds": round(exact_seconds, 4),
                }
            )
    # Catalog-conditioned execution controls use real records and prove both branches can work.
    titles = [
        recipe.name
        for recipe in eligible
        if len(recipe.name.split()) > 1 and " or " not in recipe.name.casefold()
    ]
    positive = []
    for a, b in zip(titles[::2], titles[1::2], strict=False):
        q = a + " or " + b
        pair = named.discover(q, eligible)
        if pair:
            for option in pair:
                ordered = named.answer(q, option.recipe_id, eligible)
                assert ordered[0].id == option.recipe_id and set(x.id for x in ordered) == allowed
                subset = [rec for rec in eligible if rec.id != option.recipe_id]
                assert named.answer(q, option.recipe_id, subset) == subset
            positive.append([q, [o.recipe_id for o in pair]])
        if len(positive) == 12:
            break
    assert len(positive) == 12
    write(
        ROOT / "evidence.json.gz",
        {
            "snapshot_sha256": sha,
            "native": native,
            "choice": ask,
            "mechanism_controls": positive,
            "catalog": gaps(recipes, ids),
        },
    )
    print(
        json.dumps(
            {
                "native": len(native),
                "ordinary_first": sum(r["old_rank"] == 1 for r in native),
                "ordinary_five": sum(r["old_rank"] <= 5 for r in native),
                "new_first": sum(r["new_rank"] == 1 for r in native),
                "choice_trials": len(ask),
                "named": sum(bool(r["named_pair"]) for r in ask),
                "strict": sum(bool(r["strict_pair"]) for r in ask),
            }
        )
    )


if __name__ == "__main__":
    run()
