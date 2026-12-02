"""Verify and replay the second everyday coverage bundle in isolated SQLite."""

import argparse
import gzip
import hashlib
import json
import re
import unicodedata
from collections import Counter
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.core.database import Base
from app.core.ingredients import RESTRICTION_TAGS, UNITS
from app.core.recipe_quality import KINDS, recipe_quality
from app.core.recipe_quality import POLICY as QUALITY_POLICY
from app.data.ingestion.mappings import CANONICAL
from app.data.ingestion.wikibooks import plain
from app.data.promote_discovery_catalog import promote_discovery_catalog
from app.models import ImportedRecipe, Ingredient, IngredientPrice, Recipe
from research.everyday_sources.replay import load_bundle, recipe_record
from research.phase1.snapshot import candidates, columns, encoded, load, model

HERE = Path(__file__).resolve().parent
POLICY = "everyday-source-coverage-second-v1"


def title_key(value):
    return "_".join(re.findall(r"[^\W_]+", unicodedata.normalize("NFKC", value).casefold()))


def validate(baseline, bundle, evidence=None):
    if bundle["policy"] != POLICY or not bundle["recipes"]:
        raise ValueError("Unsupported or empty second everyday coverage bundle")
    identities, names, dishes, native_titles = set(), set(), set(), set()
    for row in baseline["recipes"]:
        names.add(title_key(row["recipe"]["name"]))
        if imp := row["import"]:
            identities.add((imp["source"], imp["external_id"]))
            data = imp["data"]
            if imp["source"] == "howtocook":
                native = (data.get("semantic_metadata") or {}).get("native_title")
                if native:
                    native_titles.add(title_key(native))
            if dish := (data.get("quality_review") or {}).get("dish_key"):
                dishes.add(dish)
    if evidence is not None:
        if evidence["policy"] != POLICY or len(evidence["sources"]) != len(bundle["recipes"]):
            raise ValueError("Evidence inventory differs from the candidate bundle")
    for idx, record in enumerate(bundle["recipes"]):
        data, quality = record["data"], record["quality"]
        key = (data["source"], data["external_id"])
        name = title_key(data["name"])
        dish = quality["dish_key"]
        native = title_key(data["page_title"]) if key[0] == "howtocook" else None
        ingredients = data["ingredients"]
        uncertainty = set(record["review"]["uncertain_restrictions"])
        if (
            key in identities
            or name in names
            or dish in dishes
            or native in native_titles
            or quality["category"] not in KINDS - {"component", "incomplete"}
            or quality
            != {
                "policy": QUALITY_POLICY,
                "source": key[0],
                "external_id": key[1],
                "name": data["name"],
                "content_hash": data["content_hash"],
                **data["coverage_review"],
            }
            or not ingredients
            or any(not i["source_measure"] or not i["source_locator"] for i in ingredients)
            or (
                any(i["canonical"] == "cooking oil" for i in ingredients)
                and not {"peanut", "soy"} <= uncertainty
            )
            or any(not tag.startswith("contains-") for tag in record["review"]["tags"])
        ):
            raise ValueError(f"Duplicate or invalid reviewed dish: {data['name']}")
        identities.add(key)
        names.add(name)
        dishes.add(dish)
        if native:
            native_titles.add(native)
        if evidence is not None:
            raw = evidence["sources"][idx]
            if (
                (raw["source"], raw["external_id"]) != key
                or raw["content_hash"] != data["content_hash"]
                or raw["revision_url"] != data["revision_url"]
                or raw["license"] != data["license"]
                or hashlib.sha256(raw["source_text"].encode()).hexdigest() != raw["original_sha256"]
                or raw["original_sha256"] != data["original_source"]["sha256"]
            ):
                raise ValueError(f"Pinned source evidence differs: {data['name']}")
            for item in ingredients:
                refs = item["source_locator"].split(",")
                original = "\n".join(raw["locators"][ref[0]][int(ref[1:]) - 1] for ref in refs)
                if original != item["original"]:
                    raise ValueError(f"Ingredient locator differs: {data['name']}")
                if selected := item.get("selected_source_text"):
                    source_text = plain(original) if key[0] == "wikibooks" else original
                    if selected not in source_text or not item["source_measure"].startswith(
                        selected
                    ):
                        raise ValueError(f"Selected source alternative differs: {data['name']}")


def replay(baseline, bundle, evidence=None):
    validate(baseline, bundle, evidence)
    # The research supplement is registered only during this disposable replay.
    extra = {row["name"]: row for row in bundle.get("reviewed_identities", [])}
    if len(extra) != len(bundle.get("reviewed_identities", [])) or any(
        name in CANONICAL
        or row["unit"] not in UNITS
        or set(row["tags"]) - RESTRICTION_TAGS
        or {f"contains-{r}" for r in row["uncertain_restrictions"]} - RESTRICTION_TAGS
        for name, row in extra.items()
    ):
        raise ValueError("Invalid or colliding research ingredient identity")
    with patch.dict(CANONICAL, extra):
        return _replay_in_sqlite(baseline, bundle)


def _replay_in_sqlite(baseline, bundle):
    engine = create_engine("sqlite://")
    try:
        Base.metadata.create_all(engine)
        with Session(engine) as session, session.begin():
            old = candidates(baseline)
            used = {line.ingredient_id for recipe in old for line in recipe.ingredients}
            session.add_all(old)
            session.add_all(
                model(Ingredient, row["ingredient"])
                for row in baseline["ingredients"]
                if row["ingredient"]["id"] not in used
            )
            session.flush()
            before = {r.id: recipe_record(r) for r in old}
            prices = [
                columns(row)
                for row in session.scalars(select(IngredientPrice).order_by(IngredientPrice.id))
            ]
            dry_run = promote_discovery_catalog(session, bundle=bundle)
            assert session.query(Recipe).count() == len(before)
            applied = promote_discovery_catalog(session, bundle=bundle, dry_run=False)
            retry = promote_discovery_catalog(session, bundle=bundle, dry_run=False)
            records = bundle["recipes"]
            assert dry_run["recipes_added"] == applied["recipes_added"] == len(records)
            assert retry["recipes_added"] == 0
            assert [
                columns(row)
                for row in session.scalars(select(IngredientPrice).order_by(IngredientPrice.id))
            ] == prices
            imports = {
                (row.source, row.external_id): row
                for row in session.scalars(select(ImportedRecipe))
            }
            appended = []
            nullable = Counter()
            for record in records:
                data = record["data"]
                imported = imports[data["source"], data["external_id"]]
                imported.data = {**imported.data, "quality_review": record["quality"]}
                assert recipe_quality(imported.recipe) == record["quality"]
                lines = {
                    line.ingredient.normalized_name: line for line in imported.recipe.ingredients
                }
                assert len(lines) == len(data["ingredients"])
                for item in data["ingredients"]:
                    line = lines[item["canonical"]]
                    q = item["quantity"]
                    assert line.quantity == (None if q is None else Decimal(q))
                    assert (line.unit, line.source_measure, line.is_optional) == (
                        item["unit"],
                        item["source_measure"],
                        item["is_optional"],
                    )
                    nullable[q is None] += 1
                appended.append(recipe_record(imported.recipe))
            existing_ids = {r["ingredient"]["id"] for r in baseline["ingredients"]}
            new_ingredients = [
                {"ingredient": columns(row), "prices": []}
                for row in session.scalars(select(Ingredient).order_by(Ingredient.id))
                if row.id not in existing_ids
            ]
            assert session.query(Recipe).count() == len(before) + len(appended)
            assert all(recipe_record(r) == before[r.id] for r in old)
            snapshot = {
                **baseline,
                "environment": "isolated-second-everyday-coverage-replay",
                "recipes": baseline["recipes"] + appended,
                "ingredients": baseline["ingredients"] + new_ingredients,
                "canonical_count": baseline["canonical_count"] + len(new_ingredients),
            }
            return snapshot, {
                "baseline_recipes": len(before),
                "replay_recipes": len(snapshot["recipes"]),
                "dry_run_additions": dry_run["recipes_added"],
                "additions": applied["recipes_added"],
                "retry_additions": retry["recipes_added"],
                "prices_added": applied["prices_added"],
                "existing_prices_preserved": True,
                "existing_recipes_preserved": True,
                "measured_ingredient_rows": nullable[False],
                "nullable_ingredient_rows": nullable[True],
                "by_source": dict(Counter(r["data"]["source"] for r in records)),
                "categories": dict(Counter(r["quality"]["category"] for r in records)),
            }
    finally:
        engine.dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", required=True, type=Path)
    parser.add_argument("--snapshot", type=Path)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    if bool(args.snapshot) != bool(args.report):
        parser.error("Provide both --snapshot and --report to export the measured replay")
    baseline, baseline_hash = load(args.baseline)
    snapshot, report = replay(
        baseline,
        load_bundle(HERE / "second-candidates.json.gz"),
        load_bundle(HERE / "second-source-evidence.json.gz"),
    )
    report["baseline_payload_sha256"] = baseline_hash
    if args.snapshot:
        from research.culinary_cards.catalog_replay import meal_counts, seed_public
        from research.culinary_cards.verify_delivery import verify_sources

        if args.snapshot.exists() or args.report.exists() or args.snapshot == args.report:
            parser.error("Use separate new paths for the snapshot and report")
        payload = json.dumps(snapshot, default=encoded, sort_keys=True, ensure_ascii=False).encode()
        frozen = json.loads(payload)
        report["fidelity"] = verify_sources(baseline, frozen)
        report["payload_sha256"] = hashlib.sha256(payload).hexdigest()
        report["price_clock"] = baseline["captured_at"]
        engine = create_engine("sqlite://")
        try:
            Base.metadata.create_all(engine)
            with Session(engine) as session, session.begin():
                recipes = seed_public(session, frozen)
                report["scenarios"] = meal_counts(
                    session, datetime.fromisoformat(report["price_clock"])
                )
                assert len(recipes) == report["replay_recipes"]
        finally:
            engine.dispose()
        args.snapshot.write_bytes(gzip.compress(payload, mtime=0))
        args.report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k != "scenarios"}, indent=2))
