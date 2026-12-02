"""Derive the Ordinary release subset from the pinned reviewed publisher cohort."""

import argparse
import gzip
import json
from collections import Counter
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.core.database import Base
from app.data.ingestion.mappings import CANONICAL
from app.schemas.constraints import MealSearchConstraints
from app.services.recommendations import evaluate_recipe
from research.culinary_cards.catalog_replay import meal_counts, seed_public
from research.everyday_sources import declared_diets, reviewed_release, second_replay
from research.everyday_sources import second_replay_adjudicated as v4
from research.everyday_sources import second_replay_v2 as v2
from research.everyday_sources import second_replay_v3 as v3
from research.phase1.snapshot import encoded, load

HERE = Path(__file__).resolve().parent
VERSION = "everyday-source-coverage-ordinary-release"
SNAPSHOT = "ordinary-release-catalog.json.gz"
REPORT = "ordinary-release-feasibility.json"
REVIEWED_PINS = {
    reviewed_release.SNAPSHOT: "7e6f0e9afe261de0a669b1c578fe65e4a4a6f9e7342b0eebaede2a9f2000a5ae",
    reviewed_release.REPORT: "d6f885e1de8eb1e80cc6bda6553dbe0a6b9d5fb5dc3244ca6a1556390efb9f14",
}
KEY = v2.record_key

# Source keys govern admission. Reviewed IDs identify the record in the verdict.
HOLDS = {
    ("wikibooks", "20265"): (1065, "i2,i16", "Unspecified peppercorns and bean sprouts narrowed."),
    ("wikibooks", "17921"): (1131, "i13", "Generic bean sprouts narrowed to mung bean sprouts."),
    ("wikibooks", "257299"): (
        1133,
        "s10,s11",
        "Final chicken doneness check lacks source support.",
    ),
    ("wikibooks", "298548"): (1155, "s3,s5,s9,s10", "Rice check repurposed as chicken doneness."),
    ("wikibooks", "111143"): (1176, "s9,s10,s11,s12", "Final shrimp doneness check unsupported."),
    ("howtocook", "howtocook-2e8d27218fc69e2c"): (1050, "i6,s1,s2,s3", "No step uses salt."),
    ("howtocook", "howtocook-6bb8f801a8b8e8c2"): (1124, "q6,s5,s6", "Egg frying is unresolved."),
    ("wikibooks", "256191"): (1185, "i4,s3,s6", "Invented caper step and specific salad greens."),
    ("wikibooks", "464693"): (1137, "i4,s1,s2", "Invented annatto incorporation step."),
    ("howtocook", "howtocook-515e68668fde3909"): (1030, "i3,q3,s8", "Milk display omits serving."),
    ("howtocook", "howtocook-c8756846df80e0f4"): (1038, "s6", "Conflicting sauce sequence."),
    ("wikibooks", "203061"): (1112, "i2,s1,s3,s4", "Oil display omits a cooking step's measure."),
    ("howtocook", "howtocook-c75ae014f76e19cd"): (1031, "q1", "Approximate egg count made exact."),
    ("howtocook", "howtocook-c3250cf8bae4fdf3"): (
        1143,
        "i3,q2,s1",
        "Unknown bag count and unsupported corn boiling.",
    ),
    ("wikibooks", "252232"): (1123, "i1", "Ambiguous weight priced as the five-steak total."),
    ("wikibooks", "166836"): (1180, "i2,i3", "Heaped spoons converted to exact volume."),
    ("basedcooking", "blueberry-smoothie"): (1104, "i5,i6", "Optional oats and vanilla narrowed."),
    ("wikibooks", "134187"): (1152, "i10", "Unspecified hot Thai chilies narrowed to bird chili."),
}


def _derive(baseline):
    parent = json.loads(
        reviewed_release.pinned(
            HERE / reviewed_release.REPORT, REVIEWED_PINS[reviewed_release.REPORT]
        )
    )
    inputs = parent["operator_input"]
    reviewed_release.verify_input_files(inputs)
    adjudicated, evidence, ledger = v4.load_correction(baseline)
    bundle, changes = declared_diets.apply_overlay(adjudicated, evidence)
    for label, value in (
        ("bundle", adjudicated),
        ("evidence", evidence),
        ("ledger", ledger),
        ("reviewed_bundle", bundle),
    ):
        if v3.hash_value(value) != inputs[f"{label}_sha256"]:
            raise ValueError(f"Reviewed input differs: {label}")
    inherited = {KEY(row): row for row in ledger["held"]}
    archived = second_replay.load_bundle(v2.original_inputs()[1])
    admitted = {KEY(row): row for row in evidence["sources"]}
    sources = {}
    for row in archived["sources"]:
        key = KEY(row)
        assert reviewed_release.sha256(row["source_text"].encode()) == row["original_sha256"]
        if key in admitted:
            assert admitted[key] == {**row, "content_hash": admitted[key]["content_hash"]}
        else:
            assert all(
                inherited[key][field] == row[field] for field in ("revision_url", "original_sha256")
            ), key
        sources[key] = admitted.get(key, row)
    assert len(sources) == 166 and len(inherited) == 8 and len(admitted) == 158
    assert sources.keys() == admitted.keys() | inherited.keys()
    assert not admitted.keys() & inherited.keys() and HOLDS.keys() <= admitted.keys()

    recipes = [row for row in bundle["recipes"] if KEY(row["data"]) not in HOLDS]
    used = {item["canonical"] for row in recipes for item in row["data"]["ingredients"]}
    final = {
        **bundle,
        "correction_version": VERSION,
        "recipes": recipes,
        "reviewed_identities": [
            row for row in bundle["reviewed_identities"] if row["name"] in used
        ],
    }
    return (
        final,
        {**evidence, "correction_version": VERSION, "sources": list(sources.values())},
        {
            **inherited,
            **{
                key: {"reason": reason, "reviewed_recipe_id": rid, "locators": refs.split(",")}
                for key, (rid, refs, reason) in HOLDS.items()
            },
        },
        changes,
        parent,
    )


def load_bundle(baseline):
    """Return the ready promotion input, all 166 source records, and the 26 held source keys."""
    bundle, sources, holds, _, _ = _derive(baseline)
    return bundle, sources, frozenset(holds)


def _verify_rows(baseline, frozen, parent, bundle, holds):
    for field in ("recipes", "ingredients"):
        assert v3.canonical_bytes(frozen[field][: len(baseline[field])]) == v3.canonical_bytes(
            baseline[field]
        )
    assert len(baseline["recipes"]) == 927
    assert all(not row["prices"] for row in frozen["ingredients"][len(baseline["ingredients"]) :])
    ingredients, prior_ingredients = (
        {row["ingredient"]["normalized_name"]: row for row in data["ingredients"]}
        for data in (frozen, parent)
    )
    old_names = {row["ingredient"]["normalized_name"] for row in baseline["ingredients"]}
    assert ingredients.keys() - old_names == {row["name"] for row in bundle["reviewed_identities"]}
    parent_rows = {KEY(row["import"]): row for row in parent["recipes"][927:]}
    frozen_rows = {KEY(row["import"]): row for row in frozen["recipes"][927:]}
    assert parent_rows.keys() - HOLDS.keys() == frozen_rows.keys()
    assert not holds.keys() & {KEY(row["import"]) for row in frozen["recipes"]}
    assert all(parent_rows[key]["recipe"]["id"] == rid for key, (rid, _, _) in HOLDS.items())
    remap = {}
    for name, new_row in ingredients.items():
        old_row = prior_ingredients[name]
        iid = new_row["ingredient"]["id"]
        remap[old_row["ingredient"]["id"]] = iid
        assert {**old_row, "ingredient": {**old_row["ingredient"], "id": iid}} == new_row, name
    assert len(remap) == len(set(remap.values())) == len(frozen["ingredients"])
    start = max(row["recipe"]["id"] for row in baseline["recipes"]) + 1
    for rid, row in enumerate(bundle["recipes"], start):
        key = KEY(row["data"])
        old, new = parent_rows[key], frozen_rows[key]
        assert new["recipe"] == {**old["recipe"], "id": rid}, key
        assert new["import"] == {**old["import"], "id": new["import"]["id"], "recipe_id": rid}, key
        assert new["tags"] == [{**tag, "recipe_id": rid} for tag in old["tags"]], key
        assert new["lines"] == sorted(
            [
                {**line, "recipe_id": rid, "ingredient_id": remap[line["ingredient_id"]]}
                for line in old["lines"]
            ],
            key=lambda line: line["ingredient_id"],
        ), key
    return parent_rows, frozen_rows


def _serve(snapshot, *, added=()):
    counts = Counter()
    engine = create_engine("sqlite://")
    try:
        Base.metadata.create_all(engine)
        with Session(engine) as session, session.begin():
            recipes = seed_public(session, snapshot)
            if added:
                for recipe in recipes[-len(added) :]:
                    required, optional = set(), set()
                    for line in recipe.ingredients:
                        name = line.ingredient.normalized_name
                        (optional if line.is_optional else required).add(name)
                    pantry = required | optional

                    def evaluate(pantry=(), *, current=recipe, **values):
                        return evaluate_recipe(
                            current,
                            MealSearchConstraints(
                                budget=None, available_ingredients=sorted(pantry), **values
                            ),
                        )

                    missing = evaluate()
                    full = evaluate(pantry, cook_now=True)
                    expected = {
                        line.ingredient.normalized_name: (
                            line.quantity,
                            line.unit,
                            line.source_measure,
                        )
                        for line in recipe.ingredients
                        if not line.is_optional
                    }
                    assert missing and full
                    for result_lines in (missing.missing_ingredients, full.covered_ingredients):
                        assert {
                            line.name: (line.quantity, line.unit, line.source_measure)
                            for line in result_lines
                        } == expected, recipe.id
                    for name in required:
                        assert evaluate(pantry - {name}, cook_now=True) is None, (recipe.id, name)
                    for name in optional:
                        assert evaluate(pantry - {name}, cook_now=True) is not None, (
                            recipe.id,
                            name,
                        )
                        assert evaluate(pantry, excluded_ingredients=[name]) is None, (
                            recipe.id,
                            name,
                        )
                    counts.update(
                        recipes=1,
                        measured_or_source_display_lines=len(required),
                        required_omissions_blocked=len(required),
                        optional_omissions_allowed_and_exclusions_blocked=len(optional),
                    )
            return meal_counts(session, datetime.fromisoformat(snapshot["captured_at"])), dict(
                counts
            )
    finally:
        engine.dispose()


def build():
    baseline, baseline_hash = load(v3.BASELINE)
    bundle, sources, holds, changes, reviewed = _derive(baseline)
    parent_raw = gzip.decompress(
        reviewed_release.pinned(
            HERE / reviewed_release.SNAPSHOT, REVIEWED_PINS[reviewed_release.SNAPSHOT]
        )
    )
    parent, parent_hash = json.loads(parent_raw), reviewed_release.sha256(parent_raw)
    assert (
        parent_hash == reviewed["payload_sha256"]
        and baseline_hash == reviewed["baseline_payload_sha256"]
    )
    with patch.dict(CANONICAL, {row["name"]: row for row in bundle["reviewed_identities"]}):
        snapshot, report = second_replay._replay_in_sqlite(baseline, bundle)
    snapshot["environment"] = VERSION
    payload = json.dumps(snapshot, default=encoded, sort_keys=True, ensure_ascii=False).encode()
    frozen = json.loads(payload)
    old, new = _verify_rows(baseline, frozen, parent, bundle, holds)
    assert len(new) == 140 and len(holds) == 26 and report["prices_added"] == 0
    inventory = []
    ingredient_lines = 0
    records = {KEY(row["data"]): row["data"] for row in bundle["recipes"]}
    for source in sources["sources"]:
        key = KEY(source)
        item = {
            field: source[field]
            for field in (
                "source",
                "external_id",
                "source_title",
                "revision_url",
                "original_sha256",
            )
        }
        if key in holds:
            hold = holds[key]
            for ref in hold.get("locators", []):
                assert source["locators"][ref[0]][int(ref[1:]) - 1], (key, ref)
            item.update(
                status="held",
                **{k: hold[k] for k in ("reason", "reviewed_recipe_id", "locators") if k in hold},
            )
        else:
            data = records[key]
            assert (
                new[key]["import"]["content_hash"] == data["content_hash"] == source["content_hash"]
            )
            assert data["original_source"]["sha256"] == source["original_sha256"]
            for line in data["ingredients"]:
                assert line["original"] == "\n".join(
                    source["locators"][ref[0]][int(ref[1:]) - 1]
                    for ref in line["source_locator"].split(",")
                ), key
                ingredient_lines += 1
            item.update(
                status="retained",
                recipe_id=new[key]["recipe"]["id"],
                reviewed_recipe_id=old[key]["recipe"]["id"],
                content_hash=source["content_hash"],
                source_ingredient_lines=len(data["ingredients"]),
            )
        inventory.append(item)
    assert (
        ingredient_lines == report["measured_ingredient_rows"] + report["nullable_ingredient_rows"]
    )
    scenarios, serving = _serve(frozen, added=new)
    parent_scenarios, _ = _serve(parent)
    baseline_ids = {row["recipe"]["id"] for row in baseline["recipes"]}
    old_to_new = {old[key]["recipe"]["id"]: row["recipe"]["id"] for key, row in new.items()}
    for name, scenario in scenarios.items():
        before = set(parent_scenarios[name]["ids"])
        assert set(scenario["ids"]) == (before & baseline_ids) | {
            old_to_new[rid] for rid in before & old_to_new.keys()
        }, name
    compressed = gzip.compress(payload, mtime=0)
    # Preserve the frozen gzip header across Python versions and operating systems.
    compressed = compressed[:9] + b"\x0a" + compressed[10:]
    report.update(
        correction_version=VERSION,
        baseline_payload_sha256=baseline_hash,
        reviewed_payload_sha256=parent_hash,
        payload_sha256=reviewed_release.sha256(payload),
        snapshot_file_sha256=reviewed_release.sha256(compressed),
        price_clock=baseline["captured_at"],
        exact_baseline_section_sha256={
            field: v3.hash_value(baseline[field]) for field in ("recipes", "ingredients")
        },
        existing_ingredient_rows=len(baseline["ingredients"]),
        existing_price_rows=sum(len(row["prices"]) for row in baseline["ingredients"]),
        new_ingredient_rows=len(bundle["reviewed_identities"]),
        unused_reviewed_identity_names=sorted(
            row["ingredient"]["normalized_name"]
            for row in parent["ingredients"][len(baseline["ingredients"]) :]
            if row["ingredient"]["normalized_name"]
            not in {item["name"] for item in bundle["reviewed_identities"]}
        ),
        retained_source_ingredient_lines=ingredient_lines,
        diet_overlay=[
            {**change, "recipe_id": new[KEY(change)]["recipe"]["id"]}
            for change in changes
            if KEY(change) in new
        ],
        publisher_inventory=inventory,
        held_sources=len(holds),
        targeted_holds_absent=len(HOLDS),
        source_archive_sha256=v3.PINS[v2.original_inputs()[1]],
        reentry="Re-adjudicate the pinned source or a newly pinned revision against the recorded "
        "finding, then regenerate this release and verify production serving for the new hash.",
        serving_checks=serving,
        scenarios=scenarios,
        operator_input={
            "derivation": "research.everyday_sources.ordinary_release.load_bundle(baseline)",
            "bundle_sha256": v3.hash_value(bundle),
            "evidence_sha256": v3.hash_value(sources),
            "held_source_keys_sha256": v3.hash_value(sorted(holds)),
            "pinned_input_file_sha256": {
                **reviewed["operator_input"]["pinned_input_file_sha256"],
                **{
                    (HERE / name).relative_to(v3.ROOT).as_posix(): sha
                    for name, sha in REVIEWED_PINS.items()
                },
            },
            "baseline_recipes": 927,
            "admitted": len(new),
            "held": len(holds),
            "publisher_rows": len(inventory),
            "total": len(frozen["recipes"]),
        },
    )
    return compressed, v3.canonical_bytes(report) + b"\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=HERE)
    args = parser.parse_args()
    snapshot, report = build()
    for name, raw in ((SNAPSHOT, snapshot), (REPORT, report)):
        (args.output_dir / name).write_bytes(raw)
        print(f"{reviewed_release.sha256(raw)}  {name}")


if __name__ == "__main__":
    main()
