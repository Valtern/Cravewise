"""Verify or apply the pinned Ordinary catalog expansion from a full offline checkout."""

import argparse
import gzip
import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import create_engine, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, joinedload, selectinload

from app.core.config import get_settings
from app.core.ingredients import RESTRICTION_TAGS, UNITS
from app.data.ingestion.mappings import CANONICAL
from app.data.ingestion.parsers import digest
from app.data.ingestion.storage import promote, stage_batch
from app.data.promote_culinary_catalog import release_inputs, verify_catalog
from app.data.promote_reviewed_catalog import reviewed_selection
from app.data.seed_catalog import check_development_target
from app.models import ImportedRecipe, Ingredient, Recipe, RecipeIngredient, RecipeTag
from research.everyday_sources import reviewed_release, second_replay_v2, source_reviewed_release
from research.everyday_sources import second_replay_v3 as v3

RELEASE_READY = True
HOLD = "Expansion activation is on hold pending independent review and release"
DEVELOPMENT_HOSTS = frozenset(
    {
        "ep-jolly-forest-b3r3tnoz.c-4.ap-southeast-1.aws.neon.tech",
        "ep-jolly-forest-b3r3tnoz-pooler.c-4.ap-southeast-1.aws.neon.tech",
    }
)
EVIDENCE_PINS = {
    "second-candidates-v2.json.gz": (
        "7c01e4acd63f1b8e43d8620fbe60276912eae5b87eb98ae6678a80d58432a0a4"
    ),
    "second-source-evidence-v2.json.gz": (
        "6b1b73803568fa391547382ef7840127a1d8efba6b150d9772504e3b3d6069ae"
    ),
    "second-candidates.json.gz": "eb3d466f6c0af895a88ef9fc80f1cd373105de05df3751f4c02abcb67aebebdb",
    "second-source-evidence.json.gz": (
        "e6ac0ff8c00afc23d9ddb141b9605692c71fb0d53be46d9cceb3e24aa47c30cf"
    ),
    "second-v2-exact-change-ledger.json": (
        "faa537fd301ecba0c4253789c90090805ad7444dbf3789cdd242db3dc3819a38"
    ),
    source_reviewed_release.SNAPSHOT: (
        "700fdb6506b7521a75d7c5a7f01f8d10c7ae2418b4e445d5d4a6bca788c50da3"
    ),
    source_reviewed_release.REPORT: (
        "d29b0d5f6f650108959c0aa901a9c9e8948315d0b471cd3346c752fe2792121f"
    ),
}
CATALOG = tuple(
    model.__table__ for model in (Ingredient, Recipe, ImportedRecipe, RecipeIngredient, RecipeTag)
)


@dataclass(frozen=True)
class Release:
    originals: dict
    baseline: dict
    final: dict
    bundle: dict
    held: frozenset
    canonical: dict
    quality: dict
    snapshot_sha256: str


def _pinned(path):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != EVIDENCE_PINS[path.name]:
        raise ValueError(f"Frozen expansion input changed: {path.name}")
    return gzip.decompress(raw) if path.suffix == ".gz" else raw


def load_release(evidence_dir: Path) -> Release:
    # The archived source-locator verifier contains assertions.
    if not __debug__:
        raise ValueError("Expansion evidence verification requires Python assertions enabled")
    originals, baseline = release_inputs()
    candidate_file, source_file = second_replay_v2.original_inputs()
    original = json.loads(_pinned(candidate_file))
    _pinned(source_file)
    _pinned(second_replay_v2.CANDIDATES)
    _pinned(second_replay_v2.EVIDENCE)
    _pinned(evidence_dir / "second-v2-exact-change-ledger.json")
    payload = _pinned(evidence_dir / source_reviewed_release.SNAPSHOT)
    final = json.loads(payload)
    report = json.loads(_pinned(evidence_dir / source_reviewed_release.REPORT))
    inputs = report["operator_input"]
    reviewed_release.verify_input_files(inputs)
    try:
        bundle, sources, held = source_reviewed_release.load_bundle(baseline)
    except AssertionError as error:
        raise ValueError(
            "Original source locators or reviewed correction evidence differ"
        ) from error
    if any(
        v3.hash_value(value) != inputs[key]
        for value, key in (
            (bundle, "bundle_sha256"),
            (sources, "evidence_sha256"),
            (sorted(held), "held_source_keys_sha256"),
        )
    ):
        raise ValueError("Expansion source evidence changed during verification")
    for archive in (original, bundle):
        for record in archive["recipes"]:
            data = record["data"]
            if (
                digest({k: v for k, v in data.items() if k != "content_hash"})
                != data["content_hash"]
            ):
                raise ValueError("Recipe source candidate content hash differs")
    snapshot_sha256 = hashlib.sha256(payload).hexdigest()
    if (
        len(final["recipes"]) != 942
        or any(final[k][: len(baseline[k])] != baseline[k] for k in ("recipes", "ingredients"))
        or final["environment"] != source_reviewed_release.VERSION
        or report["correction_version"] != source_reviewed_release.VERSION
        or report["payload_sha256"] != snapshot_sha256
        or report["snapshot_file_sha256"] != EVIDENCE_PINS[source_reviewed_release.SNAPSHOT]
        or report["prices_added"] != 0
        or (report["baseline_recipes"], report["additions"], report["replay_recipes"])
        != (927, 15, 942)
    ):
        raise ValueError("Reviewed replay differs from the frozen release")

    key = second_replay_v2.record_key
    quality = {key(row["data"]): row["quality"] for row in bundle["recipes"]}
    added = final["recipes"][927:]
    added_by_key = {key(row["import"]): row for row in added}
    if (
        len(quality) != 15
        or len(held) != 151
        or held & quality.keys()
        or quality.keys() != added_by_key.keys()
        or quality.keys() | held != {key(row["data"]) for row in original["recipes"]}
    ):
        raise ValueError("Expansion additions or held source identities differ")
    canonical = {row["name"]: row for row in bundle["reviewed_identities"]}
    if (
        len(canonical) != len(bundle["reviewed_identities"])
        or canonical.keys() & CANONICAL.keys()
        or canonical.keys()
        != {
            row["ingredient"]["normalized_name"]
            for row in final["ingredients"][len(baseline["ingredients"]) :]
        }
        or any(
            row["unit"] not in UNITS
            or set(row["tags"]) - RESTRICTION_TAGS
            or {f"contains-{r}" for r in row["uncertain_restrictions"]} - RESTRICTION_TAGS
            for row in canonical.values()
        )
    ):
        raise ValueError("Invalid offline canonical ingredient declarations")
    return Release(originals, baseline, final, bundle, held, canonical, quality, snapshot_sha256)


def check_target(url, expected_host):
    target = make_url(url)
    if target.get_backend_name() == "postgresql" and (
        target.host not in DEVELOPMENT_HOSTS
        or target.port not in (None, 5432)
        or target.query.keys() - {"sslmode", "channel_binding", "connect_timeout"}
    ):
        raise ValueError("Expansion requires the fixed development database endpoint")
    check_development_target(target, expected_host)


def _catalog(session):
    return {
        table: {
            tuple(row[col] for col in table.primary_key): dict(row)
            for row in session.execute(table.select()).mappings()
        }
        for table in CATALOG
    }


def _verify(session, release, snapshot, catalog):
    recipes = list(
        session.scalars(
            select(Recipe)
            .where(Recipe.is_active.is_(True))
            .options(
                joinedload(Recipe.import_record),
                selectinload(Recipe.ingredients).joinedload(RecipeIngredient.ingredient),
                selectinload(Recipe.tags),
            )
        )
    )
    verify_catalog(recipes, release.originals, snapshot, exact_data_for=release.quality)
    ingredients = {
        row["normalized_name"]: row["name"] for row in catalog[Ingredient.__table__].values()
    }
    for row in snapshot["ingredients"]:
        expected = row["ingredient"]
        if ingredients.get(expected["normalized_name"]) != expected["name"]:
            raise ValueError(f"Frozen canonical ingredient differs: {expected['normalized_name']}")


def _apply(session, release, before):
    imports = {
        (row["source"], row["external_id"]) for row in before[ImportedRecipe.__table__].values()
    }
    present = imports & release.quality.keys()
    if imports & release.held:
        raise ValueError("Target contains an import for a held recipe")
    if present == release.quality.keys():
        _verify(session, release, release.final, before)
        return {
            "recipes": len(release.final["recipes"]),
            "recipes_added": 0,
            "ingredients_added": 0,
        }
    if present:
        raise ValueError("Target contains a partial expansion or staged expansion imports")
    _verify(session, release, release.baseline, before)
    batch, selection = reviewed_selection(
        release.bundle["recipes"], canonical_additions=release.canonical
    )
    stage_batch(session, batch, dry_run=False)
    session.flush()
    result = promote(
        session,
        selection,
        dry_run=False,
        canonical_additions=release.canonical,
        quality_reviews=release.quality,
    )
    session.flush()
    session.expire_all()
    after = _catalog(session)
    _verify(session, release, release.final, after)
    added = release.final["recipes"][len(release.baseline["recipes"]) :]
    existing_names = {row["normalized_name"] for row in before[Ingredient.__table__].values()}
    new_ingredients = len(release.canonical.keys() - existing_names)
    deltas = (
        new_ingredients,
        len(added),
        len(added),
        sum(len(row["lines"]) for row in added),
        sum(len(row["tags"]) for row in added),
    )
    for table, delta in zip(CATALOG, deltas, strict=True):
        if len(after[table]) - len(before[table]) != delta or any(
            after[table].get(key) != row for key, row in before[table].items()
        ):
            raise ValueError(f"Expansion changed the existing or unexpected rows of {table.name}")
    if result != {"recipes_added": len(added), "prices_added": 0}:
        raise ValueError("Unexpected reviewed promotion result")
    return {
        "recipes": len(release.final["recipes"]),
        "recipes_added": len(added),
        "ingredients_added": new_ingredients,
    }


def _preview(release, catalog):
    engine = create_engine("sqlite://")
    try:
        with engine.begin() as connection:
            for table in CATALOG:
                table.create(connection)
                if catalog[table]:
                    connection.execute(table.insert(), list(catalog[table].values()))
        # The ingestion validator only reads price observations for selected prices.
        with Session(engine) as session, session.begin():
            return _apply(session, release, _catalog(session))
    finally:
        engine.dispose()


def activate(engine, evidence_dir: Path, *, dry_run=True, expected_host=None):
    """Use one target transaction. Preview applies the release only in memory."""
    if not dry_run and not RELEASE_READY:
        raise ValueError(HOLD)
    check_target(engine.url, expected_host)
    release = load_release(evidence_dir)
    with engine.connect() as connection, connection.begin():
        old_query_only = None
        try:
            if connection.dialect.name == "sqlite":
                if dry_run:
                    old_query_only = connection.exec_driver_sql("PRAGMA query_only").scalar_one()
                    connection.exec_driver_sql("PRAGMA query_only = ON")
                connection.exec_driver_sql("BEGIN" if dry_run else "BEGIN IMMEDIATE")
            elif dry_run:
                connection.execute(
                    text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
                )
            else:
                connection.execute(
                    text(
                        "LOCK TABLE recipes, imported_recipes, ingredients, "
                        "recipe_ingredients, recipe_tags IN SHARE ROW EXCLUSIVE MODE"
                    )
                )
            with Session(connection) as session:
                catalog = _catalog(session)
                result = (
                    _preview(release, catalog) if dry_run else _apply(session, release, catalog)
                )
        finally:
            if old_query_only is not None:
                connection.exec_driver_sql(f"PRAGMA query_only = {old_query_only}")
    return {"dry_run": dry_run, "release_ready": RELEASE_READY, "prices_added": 0, **result}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence-dir", type=Path, required=True)
    parser.add_argument("--expected-host")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--verify-only", action="store_true", help="Verify frozen evidence offline")
    mode.add_argument("--write", action="store_true")
    args = parser.parse_args()
    engine = None
    try:
        if args.write and not RELEASE_READY:
            raise ValueError(HOLD)
        if args.verify_only:
            release = load_release(args.evidence_dir)
            result = {
                "baseline_recipes": len(release.baseline["recipes"]),
                "recipes": len(release.final["recipes"]),
                "additions": len(release.quality),
                "held": len(release.held),
                "snapshot_payload_sha256": release.snapshot_sha256,
                "release_ready": RELEASE_READY,
            }
        else:
            url = get_settings().sqlalchemy_database_url
            if not url:
                raise ValueError("Configure the existing development database")
            check_target(url, args.expected_host)
            engine = create_engine(url)
            result = activate(
                engine, args.evidence_dir, dry_run=not args.write, expected_host=args.expected_host
            )
        print(json.dumps(result, indent=2))
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, f"Expansion activation failed: {error}\n")
    except SQLAlchemyError:
        parser.exit(1, "Expansion activation failed: database operation rolled back\n")
    finally:
        if engine:
            engine.dispose()


if __name__ == "__main__":
    main()
