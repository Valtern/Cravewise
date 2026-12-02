"""Activate only the frozen Phase 1 culinary release on an existing development catalog."""

import argparse
import gzip
import hashlib
import json
from pathlib import Path

from sqlalchemy import create_engine, inspect, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import Base, engine_for_url
from app.core.recipe_quality import KINDS
from app.core.recipe_quality import POLICY as QUALITY_POLICY
from app.data.promote_discovery_catalog import load_bundle as load_everyday
from app.data.promote_discovery_catalog import promote_discovery_catalog
from app.data.promote_evidence_repairs import promote_evidence_repairs
from app.data.promote_phase1_safety import promote_phase1_safety
from app.data.promote_quantity_estimates import promote_quantity_estimates
from app.data.promote_source_quantities import promote_source_quantities
from app.data.seed_catalog import check_development_target
from app.models import ImportedRecipe, Ingredient, Recipe, RecipeIngredient, RecipeTag
from app.repositories.recipes import list_recipe_candidates

DATA = Path(__file__).with_name("everyday_sources_catalog.json.gz")
POLICY = "everyday-source-coverage-v1"


def load_bundle(path=DATA):
    with gzip.open(path, "rt", encoding="utf-8") as stream:
        return json.load(stream)


def promote_everyday_sources(session, bundle, *, dry_run=True):
    if bundle["policy"] != POLICY:
        raise ValueError("Unsupported everyday source policy")
    reviews = {}
    dish_keys = set()
    for record in bundle["recipes"]:
        data, quality = record["data"], record["quality"]
        key = (data["source"], data["external_id"])
        expected = {
            "policy": QUALITY_POLICY,
            "source": key[0],
            "external_id": key[1],
            "name": data["name"],
            "content_hash": data["content_hash"],
            **data["coverage_review"],
        }
        if (
            quality != expected
            or quality["category"] not in KINDS - {"component", "incomplete"}
            or not quality["reason"]
            or not quality["dish_key"]
            or quality["dish_key"] in dish_keys
            or key in reviews
        ):
            raise ValueError("Invalid or duplicate everyday source quality evidence")
        if not data["ingredients"] or any(
            not line.get("source_measure") or line.get("quantity") is None
            for line in data["ingredients"]
        ):
            raise ValueError("Everyday sources require a measured ingredient inventory")
        if any(not tag.startswith("contains-") for tag in record["review"]["tags"]):
            raise ValueError("Everyday sources only retain existing constituent classifications")
        reviews[key] = quality
        dish_keys.add(quality["dish_key"])

    existing = {
        (row.source, row.external_id): row for row in session.scalars(select(ImportedRecipe))
    }
    for key, review in reviews.items():
        row = existing.get(key)
        if row and row.recipe_id and row.data.get("quality_review") != review:
            raise ValueError("Existing recipe lacks the pinned everyday source quality record")

    result = promote_discovery_catalog(session, bundle=bundle, dry_run=dry_run)
    if not dry_run:
        for row in session.scalars(select(ImportedRecipe)):
            quality = reviews.get((row.source, row.external_id))
            if quality and row.data.get("quality_review") != quality:
                row.data = {**row.data, "quality_review": quality}
        session.flush()
    return result


ROOT = Path(__file__).resolve().parents[2]
# Independent review approved the 927-recipe release identified by these pins.
RELEASE_READY = True
PINNED = {
    "research/asian_catalog/catalog_expanded.json.gz": (
        "a452ac792ce55a991eebe1eacaa26a3bdc6a9623b6f46bb5aca5c9f4a7936b8c"
    ),
    "research/culinary_cards/catalog-expanded.json.gz": (
        "89d893d4321c6d1b5d8377a0e710ff6f10d47e64a51909d8a098b8008f292cf7"
    ),
    "research/culinary_cards/catalog-safety-927.json.gz": (
        "d33c8f75e4c1d221635404ef76acc66ff60da5ffc5c8224a39436ef727770406"
    ),
    "research/culinary_cards/feasibility-safety-927.json": (
        "d79c0e75aba8960dc98292301aabe21a16eb6401cbdb17c178d9f767c5661e66"
    ),
    "research/everyday_sources/source-evidence.json.gz": (
        "5995027de2e5bc1f50134ac97cd637600c746748a77ffceb180f8f9302046446"
    ),
    "app/data/everyday_catalog.json": (
        "d97e83d056eb07b3d41190dbff6dade09447a29e193249f74f6b564776996537"
    ),
    "app/data/everyday_sources_catalog.json.gz": (
        "849d006344bc690cb77b9fc739880dcee1a041ef481d55c5f0fba266147afc3b"
    ),
    "app/data/phase1_evidence_repairs.json": (
        "a1bb65bed650ed710a7500b8635a44dfdada99c0c7c4359c60e9da14835c03f1"
    ),
    "app/data/phase1_catalog_safety.json": (
        "4d51540932cdcf0b1e0b0f3a6a32a034dec95e2989859b77e64c6b788e5cb8d6"
    ),
}


def release_inputs():
    for name, expected in PINNED.items():
        contents = (ROOT / name).read_bytes()
        if name.endswith(".json"):
            contents = contents.replace(b"\r\n", b"\n")
        if hashlib.sha256(contents).hexdigest() != expected:
            raise ValueError(f"Frozen release input changed: {name}")
    baseline = json.loads(gzip.decompress((ROOT / next(iter(PINNED))).read_bytes()))
    final = json.loads(
        gzip.decompress((ROOT / "research/culinary_cards/catalog-safety-927.json.gz").read_bytes())
    )
    if len(baseline["recipes"]) != 888 or len(final["recipes"]) != 927:
        raise ValueError("Unexpected frozen release recipe count")
    return baseline, final


def verify_release(session, baseline, final):
    if len(final["recipes"]) != 927:
        raise ValueError("Unexpected frozen 927-recipe release count")
    return verify_catalog(list_recipe_candidates(session), baseline, final)


def verify_catalog(recipes, baseline, final, *, exact_data_for=()):
    from datetime import UTC, datetime
    from decimal import Decimal

    from app.core.quantity_estimates import usable_quantity_estimate

    def key(row):
        return row["import"]["source"], row["import"]["external_id"]

    expected = {key(row): row for row in final["recipes"]}
    originals = {key(row): row["recipe"]["id"] for row in baseline["recipes"]}
    actual = {
        (r.import_record.source, r.import_record.external_id): r for r in recipes if r.import_record
    }
    if (
        len(expected) != len(final["recipes"])
        or len(actual) != len(recipes)
        or actual.keys() != expected.keys()
    ):
        raise ValueError(f"Active catalog differs from the frozen {len(expected)}-recipe release")
    names = {
        r["ingredient"]["id"]: r["ingredient"]["normalized_name"] for r in final["ingredients"]
    }
    for identity, recipe in actual.items():
        row = expected[identity]
        if identity in originals and recipe.id != originals[identity]:
            raise ValueError("Original recipe identity changed")
        for field, value in row["recipe"].items():
            if field != "id" and getattr(recipe, field) != value:
                raise ValueError(f"Recipe differs from frozen release: {identity}")
        imported = recipe.import_record
        if identity in originals and imported.id != row["import"]["id"]:
            raise ValueError("Original import identity changed")
        if any(getattr(imported, f) != row["import"][f] for f in ("source_url", "content_hash")):
            raise ValueError(f"Source identity differs from frozen release: {identity}")
        fetched_at = imported.fetched_at
        expected_fetch = datetime.fromisoformat(row["import"]["fetched_at"])
        if fetched_at.tzinfo is None:
            fetched_at = fetched_at.replace(tzinfo=UTC)
        if expected_fetch.tzinfo is None:
            expected_fetch = expected_fetch.replace(tzinfo=UTC)
        if fetched_at != expected_fetch:
            raise ValueError(f"Source timestamp differs from frozen release: {identity}")
        data = imported.data
        frozen_data = row["import"]["data"]
        if identity in exact_data_for and data != frozen_data:
            raise ValueError(f"Source evidence differs from frozen release: {identity}")
        if {k: v for k, v in data.items() if k != "quantity_estimates"} != {
            k: v for k, v in frozen_data.items() if k != "quantity_estimates"
        }:
            raise ValueError(f"Source evidence differs from frozen release: {identity}")
        if sorted(t.name for t in recipe.tags) != sorted(t["name"] for t in row["tags"]):
            raise ValueError(f"Restrictions differ from frozen release: {identity}")
        lines = {i.ingredient.normalized_name: i for i in recipe.ingredients}
        frozen_lines = {names[i["ingredient_id"]]: i for i in row["lines"]}
        if len(lines) != len(recipe.ingredients) or lines.keys() != frozen_lines.keys():
            raise ValueError(f"Ingredients differ from frozen release: {identity}")
        for name, item in lines.items():
            line = frozen_lines[name]
            if identity in originals and item.ingredient_id != line["ingredient_id"]:
                raise ValueError("Original ingredient identity changed")
            amount = Decimal(line["quantity"]) if line["quantity"] is not None else None
            if (
                item.quantity != amount
                or item.unit != line["unit"]
                or item.source_measure != line["source_measure"]
                or item.is_optional != line["is_optional"]
            ):
                raise ValueError(f"Quantity or source line differs from frozen release: {identity}")
            expected_estimate = frozen_data.get("quantity_estimates", {}).get(name)
            if expected_estimate is not None:
                expected_estimate = usable_quantity_estimate(item, candidate=expected_estimate)
            if usable_quantity_estimate(item) != expected_estimate:
                raise ValueError(f"Usable estimate differs from frozen release: {identity} {name}")
    return len(recipes)


def _apply(session, baseline, final):
    changes = {}
    final_by_id = {row["recipe"]["id"]: row for row in final["recipes"]}
    originals = {row["recipe"]["id"] for row in baseline["recipes"]}
    repaired_lines = set()
    for row in baseline["recipes"]:
        recipe_id = row["recipe"]["id"]
        final_lines = {line["ingredient_id"]: line for line in final_by_id[recipe_id]["lines"]}
        repaired_lines.update(
            (recipe_id, line["ingredient_id"])
            for line in row["lines"]
            if line["quantity"] is None
            and final_lines[line["ingredient_id"]]["quantity"] is not None
        )
    for name, operation in (
        (
            "estimates",
            lambda: promote_quantity_estimates(
                session, dry_run=False, recipe_ids=originals, repaired_lines=repaired_lines
            ),
        ),
        ("si", lambda: promote_source_quantities(session, dry_run=False)),
        ("evidence", lambda: promote_evidence_repairs(session, dry_run=False)),
        (
            "everyday",
            lambda: promote_discovery_catalog(
                session, bundle=load_everyday("everyday"), dry_run=False
            ),
        ),
        ("sources", lambda: promote_everyday_sources(session, load_bundle(), dry_run=False)),
        ("safety", lambda: promote_phase1_safety(session, dry_run=False)),
    ):
        changes[name] = operation()
        session.flush()
    if changes["evidence"]["recipes_skipped_for_drift"]:
        raise ValueError("Reviewed evidence drifted")
    return {"recipes": verify_release(session, baseline, final), "changes": changes}


def activate(session, *, dry_run=True):
    """Replay locally for preview; writes use the caller's transaction."""
    if not dry_run and not RELEASE_READY:
        raise ValueError("Phase 1 release is on hold pending independent review and release")
    if session.new or session.dirty or session.deleted:
        raise ValueError("Activation requires a clean session")
    baseline, final = release_inputs()
    if dry_run:
        engine = create_engine("sqlite://")
        try:
            Base.metadata.create_all(engine)
            with Session(engine) as copy, copy.begin(), session.no_autoflush:
                for cls in (Ingredient, Recipe, ImportedRecipe, RecipeIngredient, RecipeTag):
                    fields = [col.key for col in inspect(cls).columns]
                    rows = [
                        {name: getattr(row, name) for name in fields}
                        for row in session.scalars(select(cls))
                    ]
                    if rows:
                        copy.execute(cls.__table__.insert(), rows)
                result = _apply(copy, baseline, final)
        finally:
            engine.dispose()
    else:
        connection = session.connection()
        if (
            connection.dialect.name == "sqlite"
            and not connection.connection.driver_connection.in_transaction
        ):
            connection.exec_driver_sql("BEGIN")
        with session.begin_nested():
            result = _apply(session, baseline, final)
    return {"dry_run": dry_run, "release_ready": RELEASE_READY, **result}


def main():
    from sqlalchemy import text

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--expected-host")
    args = parser.parse_args()
    engine = None
    try:
        if args.write and not RELEASE_READY:
            raise ValueError("Phase 1 release is on hold pending independent review and release")
        url = get_settings().sqlalchemy_database_url
        if not url:
            raise ValueError("Configure the existing development database")
        check_development_target(url, args.expected_host)
        engine = engine_for_url(url)
        with Session(engine) as session, session.begin():
            if args.write and engine.dialect.name == "postgresql":
                session.execute(
                    text(
                        "LOCK TABLE recipes, imported_recipes, ingredients, "
                        "recipe_ingredients, recipe_tags IN SHARE ROW EXCLUSIVE MODE"
                    )
                )
            result = activate(session, dry_run=True)
            if args.write:
                result = activate(session, dry_run=False)
        print(json.dumps(result, indent=2))
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, f"Culinary activation failed: {error}\n")
    except SQLAlchemyError:
        parser.exit(1, "Culinary activation failed: database operation rolled back\n")
    finally:
        if engine:
            engine.dispose()


if __name__ == "__main__":
    main()
