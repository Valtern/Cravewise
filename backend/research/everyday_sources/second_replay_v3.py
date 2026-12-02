"""Derive the adjudicated v3 expansion from pinned v2 inputs and replay it offline."""

import argparse
import gzip
import hashlib
import json
from copy import deepcopy
from datetime import datetime
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.core.database import Base
from app.data.ingestion.parsers import digest
from app.repositories.recipes import list_recipe_candidates
from app.schemas.constraints import MealSearchConstraints
from app.services.recommendations import evaluate_recipe
from research.culinary_cards.catalog_replay import meal_counts, seed_public
from research.culinary_cards.verify_delivery import verify_sources
from research.everyday_sources import second_replay
from research.everyday_sources import second_replay_v2 as v2
from research.phase1.snapshot import encoded, load

ROOT = Path(__file__).resolve().parents[3]
BASELINE = ROOT / "backend/research/culinary_cards/catalog-safety-927.json.gz"
V2_LEDGER = Path(__file__).parent / "second-v2-exact-change-ledger.json"
VERSION = "everyday-source-coverage-second-v3"
PINS = {
    BASELINE: "d33c8f75e4c1d221635404ef76acc66ff60da5ffc5c8224a39436ef727770406",
    v2.CANDIDATES: "7c01e4acd63f1b8e43d8620fbe60276912eae5b87eb98ae6678a80d58432a0a4",
    v2.EVIDENCE: "6b1b73803568fa391547382ef7840127a1d8efba6b150d9772504e3b3d6069ae",
    V2_LEDGER: "faa537fd301ecba0c4253789c90090805ad7444dbf3789cdd242db3dc3819a38",
    v2.original_inputs()[0]: "eb3d466f6c0af895a88ef9fc80f1cd373105de05df3751f4c02abcb67aebebdb",
    v2.original_inputs()[1]: "e6ac0ff8c00afc23d9ddb141b9605692c71fb0d53be46d9cceb3e24aa47c30cf",
}
EDITS = {
    ("18234", "feta cheese"): ("½ pound (225 g) feta (optional)", "½ pound (225 g) feta"),
    ("128587", "olive oil"): ("3 tablespoons olive oil (optional)", "3 tablespoons olive oil"),
    ("119575", "ground veal"): (
        "500 g (18 oz/1½ lb) minced veal meat",
        "500 g (18 oz) minced veal meat",
    ),
}


def canonical_bytes(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode(
        "utf-8"
    )


def hash_value(value):
    return hashlib.sha256(canonical_bytes(value)).hexdigest()


def load_correction(baseline):
    """Return derived bundle, evidence and full ledger for offline operator verification."""
    if not __debug__:
        raise ValueError("Evidence verification requires assertions enabled")
    for path, expected in PINS.items():
        if v2.sha(path) != expected:
            raise ValueError(f"Pinned input changed: {path}")
    assert baseline == load(BASELINE)[0]
    ledger = json.loads(V2_LEDGER.read_text(encoding="utf-8"))
    bundle, evidence = v2.load_correction(baseline, ledger)
    bundle, evidence, ledger = deepcopy((bundle, evidence, ledger))
    old_records = deepcopy(bundle["recipes"])
    old_sources = deepcopy(evidence["sources"])
    held_record = next(r for r in old_records if r["data"]["external_id"] == "372176")
    held_source = next(r for r in old_sources if r["external_id"] == "372176")
    assert held_record["data"]["source"] == held_source["source"] == "wikibooks"
    held = {
        "source": "wikibooks",
        "external_id": "372176",
        "name": held_record["data"]["name"],
        "reason": "Ground chicken has no reviewed final doneness instruction.",
        "revision_url": held_source["revision_url"],
        "original_sha256": held_source["original_sha256"],
        "v2_content_hash": held_source["content_hash"],
        "v2_served_method": held_record["data"]["instructions"],
    }
    ledger["held"].append(held)
    ledger["candidate_count_after"] = 158
    ledger["v3_changes"] = []
    seen = set()
    retained, sources = [], []
    for record, source in zip(bundle["recipes"], evidence["sources"], strict=True):
        data = record["data"]
        assert v2.record_key(data) == v2.record_key(source)
        if v2.record_key(data) == ("wikibooks", "372176"):
            continue
        for item in data["ingredients"]:
            key = (data["external_id"], item["canonical"])
            if data["source"] == "wikibooks" and key in EDITS:
                before, after = EDITS[key]
                assert item["source_measure"] == before and not item["is_optional"]
                ledger["v3_changes"].append(
                    {
                        "source": data["source"],
                        "external_id": key[0],
                        "ingredient": key[1],
                        "locator": item["source_locator"],
                        "before": before,
                        "after": after,
                        "v2_content_hash": data["content_hash"],
                    }
                )
                item["source_measure"] = after
                seen.add(key)
        if any(change["external_id"] == data["external_id"] for change in ledger["v3_changes"]):
            new_hash = digest({k: v for k, v in data.items() if k != "content_hash"})
            for part in (data, record["review"], record["quality"], source):
                part["content_hash"] = new_hash
        retained.append(record)
        sources.append(source)
    assert seen == EDITS.keys() and len(retained) == len(sources) == 158
    for selection in ledger["selected_measures"]:
        key = (selection["external_id"], selection["ingredient"])
        if selection["source"] == "wikibooks" and key in EDITS:
            assert selection["after"] == EDITS[key][0]
            selection["after"] = EDITS[key][1]
        if (selection["source"], selection["external_id"]) == ("wikibooks", "372176"):
            selection["after"] = None
            selection["disposition"] = "held"
    used = {i["canonical"] for record in retained for i in record["data"]["ingredients"]}
    retired = [i for i in bundle["reviewed_identities"] if i["name"] not in used]
    ledger["v3_retired_identities"] = retired
    bundle["reviewed_identities"] = [i for i in bundle["reviewed_identities"] if i["name"] in used]
    bundle["recipes"], evidence["sources"] = retained, sources
    for doc in (bundle, evidence, ledger):
        doc["correction_version"] = VERSION
        doc["v2_candidate_sha256"] = PINS[v2.CANDIDATES]
        doc["v2_evidence_sha256"] = PINS[v2.EVIDENCE]
        doc["v2_ledger_sha256"] = PINS[V2_LEDGER]
    # Reversing the four adjudicated edits must recover every retained v2 row.
    restored = deepcopy(retained)
    for record in restored:
        data = record["data"]
        for item in data["ingredients"]:
            key = (data["external_id"], item["canonical"])
            if data["source"] == "wikibooks" and key in EDITS:
                item["source_measure"] = EDITS[key][0]
        original = next(r for r in old_records if v2.record_key(r["data"]) == v2.record_key(data))
        for part, old_part in zip(
            (data, record["review"], record["quality"]),
            (original["data"], original["review"], original["quality"]),
            strict=True,
        ):
            part["content_hash"] = old_part["content_hash"]
        assert record == original
    for source in sources:
        original = next(s for s in old_sources if v2.record_key(s) == v2.record_key(source))
        assert {**source, "content_hash": original["content_hash"]} == original
    # Validate every source row and original locator, including the held publisher row.
    assert len(old_records) == len(old_sources) == 159
    assert all(
        a["data"]["original_source"] == b["data"]["original_source"]
        for a, b in zip((r for r in old_records if r is not held_record), retained, strict=True)
    )
    projected = deepcopy(bundle)
    for record in projected["recipes"]:
        for item in record["data"]["ingredients"]:
            if item.get("selected_source_text"):
                item["source_measure"] = item["selected_source_text"]
    second_replay.validate(baseline, projected, evidence)
    assert len(ledger["held"]) == 8
    return bundle, evidence, ledger


def replay(baseline):
    bundle, evidence, ledger = load_correction(baseline)
    snapshot, report = second_replay.replay(baseline, bundle)
    snapshot["environment"] = VERSION
    payload = json.dumps(snapshot, default=encoded, sort_keys=True, ensure_ascii=False).encode()
    frozen = json.loads(payload)
    for name in ("recipes", "ingredients"):
        assert frozen[name][: len(baseline[name])] == baseline[name]
    assert (report["baseline_recipes"], report["additions"], report["replay_recipes"]) == (
        927,
        158,
        1085,
    )
    report["fidelity"] = verify_sources(baseline, frozen)
    report["baseline_prefix_exact"] = True
    report["all_baseline_prices_exact"] = all(
        a["prices"] == b["prices"]
        for a, b in zip(baseline["ingredients"], frozen["ingredients"], strict=False)
    )
    assert report["all_baseline_prices_exact"] and report["prices_added"] == 0
    report["payload_sha256"] = hashlib.sha256(payload).hexdigest()
    report["price_clock"] = baseline["captured_at"]
    report["correction_version"] = VERSION
    engine = create_engine("sqlite://")
    try:
        Base.metadata.create_all(engine)
        with Session(engine) as session, session.begin():
            recipes = seed_public(session, frozen)
            serving_ledger = {
                **ledger,
                "changes": [
                    c
                    for c in ledger["changes"]
                    if v2.record_key(c) not in {v2.record_key(h) for h in ledger["held"]}
                ],
            }
            report["serving_regressions"] = v2.verify_serving(session, bundle, serving_ledger)
            rows = {
                (r.import_record.source, r.import_record.external_id): r
                for r in list_recipe_candidates(session)
                if r.import_record
            }
            served = []
            for (external_id, ingredient), (_, expected) in EDITS.items():
                recipe = rows["wikibooks", external_id]
                required = {
                    line.ingredient.normalized_name
                    for line in recipe.ingredients
                    if not line.is_optional
                }

                def evaluate(recipe=recipe, **values):
                    return evaluate_recipe(
                        recipe, MealSearchConstraints.model_validate({"budget": None, **values})
                    )

                missing = evaluate()
                covered = evaluate(cook_now=True, available_ingredients=sorted(required))
                assert missing is not None and covered is not None and ingredient in required
                assert {i.name: i.source_measure for i in missing.missing_ingredients}[
                    ingredient
                ] == expected
                assert {i.name: i.source_measure for i in covered.covered_ingredients}[
                    ingredient
                ] == expected
                assert (
                    evaluate(cook_now=True, available_ingredients=sorted(required - {ingredient}))
                    is None
                )
                served.append(
                    {
                        "external_id": external_id,
                        "ingredient": ingredient,
                        "measure": expected,
                        "missing_and_covered_checked": True,
                        "omission_blocks_cook_now": True,
                    }
                )
            report["adjudicated_serving_checks"] = served
            report["scenarios"] = meal_counts(
                session, datetime.fromisoformat(report["price_clock"])
            )
            assert len(recipes) == 1085
    finally:
        engine.dispose()
    report["operator_v3_input"] = {
        "derivation": "research.everyday_sources.second_replay_v3.load_correction(baseline)",
        "canonical_hash_encoding": "UTF-8 JSON, sorted keys, ensure_ascii=false, compact",
        "bundle_sha256": hash_value(bundle),
        "evidence_sha256": hash_value(evidence),
        "ledger_sha256": hash_value(ledger),
        "baseline_path": str(BASELINE.relative_to(ROOT)).replace("\\", "/"),
        "v2_ledger_path": str(V2_LEDGER.relative_to(ROOT)).replace("\\", "/"),
        "pinned_input_file_sha256": {
            str(p.relative_to(ROOT)).replace("\\", "/"): h for p, h in PINS.items()
        },
        "baseline_recipes": 927,
        "admitted": 158,
        "held": 8,
        "total": 1085,
        "publisher_rows": 166,
    }
    return payload, report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", required=True, type=Path)
    parser.add_argument("--report", required=True, type=Path)
    args = parser.parse_args()
    if (
        args.snapshot.exists()
        or args.report.exists()
        or args.snapshot.resolve() == args.report.resolve()
    ):
        parser.error("Use separate new snapshot and report paths")
    baseline, baseline_hash = load(BASELINE)
    payload, report = replay(baseline)
    compressed = gzip.compress(payload, mtime=0)
    report["baseline_payload_sha256"] = baseline_hash
    report["snapshot_file_sha256"] = hashlib.sha256(compressed).hexdigest()
    report["derivation_code_sha256"] = v2.sha(Path(__file__))
    args.snapshot.write_bytes(compressed)
    args.report.write_bytes(
        (json.dumps(report, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    )
    print(
        json.dumps(
            {k: v for k, v in report.items() if k != "scenarios"}, indent=2, ensure_ascii=True
        )
    )


if __name__ == "__main__":
    main()
