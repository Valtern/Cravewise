"""Replay and verify the offline, versioned second everyday coverage correction."""

import argparse
import gzip
import hashlib
import json
from collections import Counter
from copy import deepcopy
from datetime import datetime
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.core.database import Base
from app.repositories.recipes import list_recipe_candidates
from app.schemas.constraints import MealSearchConstraints
from app.services.recommendations import evaluate_recipe
from research.culinary_cards.catalog_replay import meal_counts, seed_public
from research.culinary_cards.verify_delivery import verify_sources
from research.everyday_sources import second_replay
from research.phase1.snapshot import encoded, load

HERE = Path(__file__).resolve().parent
VERSION = "everyday-source-coverage-second-v2"
CANDIDATES = HERE / "second-candidates-v2.json.gz"
EVIDENCE = HERE / "second-source-evidence-v2.json.gz"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def record_key(row):
    return row["source"], row["external_id"]


def original_inputs():
    return HERE / "second-candidates.json.gz", HERE / "second-source-evidence.json.gz"


def load_correction(baseline, ledger):
    bundle, evidence = map(second_replay.load_bundle, (CANDIDATES, EVIDENCE))
    before_path, raw_path = original_inputs()
    before, raw = map(second_replay.load_bundle, (before_path, raw_path))
    second_replay.validate(baseline, before, raw)
    for doc in (bundle, evidence, ledger):
        if (
            doc["correction_version"] != VERSION
            or doc["original_candidate_sha256"] != sha(before_path)
            or doc["original_evidence_sha256"] != sha(raw_path)
        ):
            raise ValueError("Correction points to different original inputs")

    old_sources = {record_key(row): row for row in raw["sources"]}
    expected_holds = {record_key(row) for row in ledger["held"]}
    assert {record_key(row["data"]) for row in bundle["recipes"]} == (
        old_sources.keys() - expected_holds
    )
    old_records = {record_key(row["data"]): row["data"] for row in before["recipes"]}
    all_selections = [
        (record_key(row), item)
        for row in old_records.values()
        for item in row["ingredients"]
        if item.get("selected_source_text")
    ]
    audit = ledger["selected_measures"]
    assert len(all_selections) == len(audit) == 105
    for ((source, external_id), item), entry in zip(all_selections, audit, strict=True):
        assert (source, external_id, item["canonical"], item["source_measure"]) == (
            entry["source"],
            entry["external_id"],
            entry["ingredient"],
            entry["before"],
        )
        assert (entry["after"] is None) == ((source, external_id) in expected_holds)
    displayed = {
        (*record_key(row), row["ingredient"]): row["after"] for row in audit if row["after"]
    }

    # The v1 evidence validator expects a literal prefix. Validate a projection
    # with the unchanged source fragment and verify the new display separately.
    legacy = deepcopy(bundle)
    verified_measures = set()
    for wrapper, pinned in zip(legacy["recipes"], evidence["sources"], strict=True):
        data = wrapper["data"]
        key = record_key(data)
        original = old_records[key]
        assert data["original_source"] == original["original_source"]
        assert data["license"] == original["license"]
        assert pinned == {**old_sources[key], "content_hash": data["content_hash"]}
        for item in data["ingredients"]:
            if selection := item.get("selected_source_text"):
                measure_key = (*key, item["canonical"])
                assert item["source_measure"] == displayed[measure_key]
                item["source_measure"] = selection
                verified_measures.add(measure_key)
    assert verified_measures == displayed.keys()
    second_replay.validate(baseline, legacy, evidence)
    return bundle, evidence


def verify_serving(session, bundle, ledger):
    """Exercise the normal Phase 1 evaluator with repository-loaded candidates."""
    rows = {
        (r.import_record.source, r.import_record.external_id): r
        for r in list_recipe_candidates(session)
        if r.import_record
    }
    held = {record_key(row) for row in ledger["held"]}
    assert not held & rows.keys()

    def evaluate(recipe, **values):
        return evaluate_recipe(
            recipe, MealSearchConstraints.model_validate({"budget": None, **values})
        )

    selected = Counter()
    required_regressions = 0
    oil_holds = 0
    for record in bundle["recipes"]:
        data = record["data"]
        recipe = rows[record_key(data)]
        items = data["ingredients"]
        pantry = sorted(i["canonical"] for i in items if not i["is_optional"])
        unrestricted = evaluate(recipe)
        cooked = evaluate(recipe, available_ingredients=pantry, cook_now=True)
        assert unrestricted is not None and cooked is not None, data["name"]
        assert cooked.instructions.split("\n\nSource:", 1)[0].startswith(data["instructions"])
        exposed = {row.name: row.source_measure for row in unrestricted.missing_ingredients}
        covered = {row.name: row.source_measure for row in cooked.covered_ingredients}
        assert (
            exposed
            == covered
            == {i["canonical"]: i["source_measure"] for i in items if not i["is_optional"]}
        )
        for item in items:
            if item.get("selected_source_text"):
                selected["optional" if item["is_optional"] else "required"] += 1
        if "cooking oil" in {i["canonical"] for i in items}:
            for restriction in ("peanut", "soy"):
                assert evaluate(recipe, restrictions=[restriction]) is None
            for excluded in ("peanut oil", "soybean oil"):
                assert evaluate(recipe, excluded_ingredients=[excluded]) is None
            oil_holds += 1
        if "contains-beef" in record["review"]["tags"]:
            assert evaluate(recipe, restrictions=["beef"]) is None
            assert evaluate(recipe, excluded_ingredients=["beef"]) is None
    for change in ledger["changes"]:
        recipe = rows[record_key(change)]
        required = {
            line.ingredient.normalized_name for line in recipe.ingredients if not line.is_optional
        }
        for name, edits in change["ingredients"].items():
            if edits.get("is_optional") == {"before": True, "after": False}:
                assert name in required
                assert (
                    evaluate(recipe, cook_now=True, available_ingredients=sorted(required - {name}))
                    is None
                )
                required_regressions += 1
    veal = rows["wikibooks", "119575"]
    assert "contains-beef" in {tag.name for tag in veal.tags}
    assert any(line.ingredient.normalized_name == "ground veal" for line in veal.ingredients)
    return {
        "retained_optional_selections_checked_in_storage": selected["optional"],
        "retained_required_selections_checked_in_serving": selected["required"],
        "cook_now_single_ingredient_regressions": required_regressions,
        "generic_oil_recipes_with_four_verified_holds": oil_holds,
        "beef_restriction_and_direct_exclusion_checked": True,
        "held_recipes_absent": len(held),
    }


def replay(baseline, ledger):
    bundle, evidence = load_correction(baseline, ledger)
    snapshot, report = second_replay.replay(baseline, bundle)
    snapshot["environment"] = VERSION
    payload = json.dumps(snapshot, default=encoded, sort_keys=True, ensure_ascii=False).encode()
    frozen = json.loads(payload)
    for name in ("recipes", "ingredients"):
        assert frozen[name][: len(baseline[name])] == baseline[name]
    report["fidelity"] = verify_sources(baseline, frozen)
    report["payload_sha256"] = hashlib.sha256(payload).hexdigest()
    report["price_clock"] = baseline["captured_at"]
    report["correction_version"] = VERSION
    report["selected_measures_reviewed"] = len(ledger["selected_measures"])
    report["evidence_sources"] = len(evidence["sources"])
    engine = create_engine("sqlite://")
    try:
        Base.metadata.create_all(engine)
        with Session(engine) as session, session.begin():
            recipes = seed_public(session, frozen)
            report["serving_regressions"] = verify_serving(session, bundle, ledger)
            report["scenarios"] = meal_counts(
                session, datetime.fromisoformat(report["price_clock"])
            )
            assert len(recipes) == report["replay_recipes"]
    finally:
        engine.dispose()
    return payload, report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("baseline", "ledger", "snapshot", "report"):
        parser.add_argument(f"--{name}", required=True, type=Path)
    args = parser.parse_args()
    if (
        args.snapshot.exists()
        or args.report.exists()
        or args.snapshot.resolve() == args.report.resolve()
    ):
        parser.error("Use separate new snapshot and report paths")
    baseline, baseline_hash = load(args.baseline)
    ledger = json.loads(args.ledger.read_text("utf-8"))
    payload, report = replay(baseline, ledger)
    snapshot = gzip.compress(payload, mtime=0)
    report.update(
        baseline_payload_sha256=baseline_hash,
        baseline_file_sha256=sha(args.baseline),
        candidate_file_sha256=sha(CANDIDATES),
        evidence_file_sha256=sha(EVIDENCE),
        ledger_file_sha256=sha(args.ledger),
        snapshot_file_sha256=hashlib.sha256(snapshot).hexdigest(),
    )
    args.snapshot.write_bytes(snapshot)
    args.report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k != "scenarios"}, indent=2))


if __name__ == "__main__":
    main()
