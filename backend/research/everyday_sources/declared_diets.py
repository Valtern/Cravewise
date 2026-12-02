"""Apply source-pinned dietary declarations to an adjudicated candidate bundle offline."""

import hashlib
import json
import re
from copy import deepcopy
from pathlib import Path

LEDGER = Path(__file__).with_name("declared-diets.json")


def binding(data):
    # Ignore measured quantities and display text, but fail closed on every identity,
    # source selection, optionality, or served method change.
    fields = ("canonical", "original", "source_locator", "selected_source_text", "is_optional")
    return {
        "ingredients": [{k: i.get(k) for k in fields} for i in data["ingredients"]],
        "instructions": data["instructions"],
    }


def apply_overlay(bundle, evidence):
    """Return (deep-copied bundle, changes); never mutate inputs or source evidence."""
    ledger = json.loads(LEDGER.read_text(encoding="utf-8"))
    records = {(r["data"]["source"], r["data"]["external_id"]): r for r in bundle["recipes"]}
    sources = {(s["source"], s["external_id"]): s for s in evidence["sources"]}
    if len(records) != len(bundle["recipes"]) or len(sources) != len(evidence["sources"]):
        raise ValueError("Duplicate source identity")
    if len(records) != 158 or records.keys() != sources.keys():
        raise ValueError("Expected the complete retained 158-source cohort")
    declared = {(c["source"], c["external_id"]) for c in ledger["claims"]}
    pattern = re.compile(ledger["screen"], re.I)
    found = {
        key
        for key, row in sources.items()
        if pattern.search(row["source_title"] + "\n" + row["source_text"])
    }
    if found != declared or len(declared) != len(ledger["claims"]):
        raise ValueError("Diet declaration inventory changed")
    out, changes = deepcopy(bundle), []
    target = {(r["data"]["source"], r["data"]["external_id"]): r for r in out["recipes"]}
    for entry in ledger["claims"]:
        key = (entry["source"], entry["external_id"])
        if key not in records or key not in sources:
            raise ValueError(f"Missing audited source: {key}")
        data, source = records[key]["data"], sources[key]
        if (
            source["original_sha256"] != entry["original_sha256"]
            or hashlib.sha256(source["source_text"].encode("utf-8")).hexdigest()
            != entry["original_sha256"]
            or data["original_source"]["sha256"] != entry["original_sha256"]
            or binding(data) != entry["binding"]
            or any(
                q not in (source["source_title"] + "\n" + source["source_text"])
                for q in entry["quotes"] + entry["supporting_quotes"]
            )
        ):
            raise ValueError(f"Audited evidence or selected recipe changed: {key}")
        for item in data["ingredients"]:
            try:
                original = "\n".join(
                    source["locators"][ref[0]][int(ref[1:]) - 1]
                    for ref in item["source_locator"].split(",")
                )
            except (KeyError, IndexError, ValueError) as exc:
                raise ValueError(f"Invalid source locator: {key}") from exc
            if original != item["original"]:
                raise ValueError(f"Ingredient source differs: {key}")
        tags = entry["add_tags"]
        if not tags:
            continue
        review = target[key]["review"]
        if set(review["tags"]) & {"vegetarian", "vegan"}:
            raise ValueError(f"Diet already present; review overlay order: {key}")
        if (
            review["uncertain_restrictions"] != entry["uncertain_restrictions"]
            or review["tags"] != entry["existing_tags"]
        ):
            raise ValueError(f"Restrictions changed since audit: {key}")
        review["tags"] = sorted(review["tags"] + tags)
        changes.append(
            {
                "source": key[0],
                "external_id": key[1],
                "original_sha256": entry["original_sha256"],
                "added_tags": tags,
            }
        )
    return out, changes


def test_inputs():
    from research.everyday_sources import second_replay_adjudicated, second_replay_v3
    from research.phase1.snapshot import load

    bundle, evidence, _ = second_replay_adjudicated.load_correction(
        load(second_replay_v3.BASELINE)[0]
    )
    return bundle, evidence


def replay():
    """Reproduce promotion and serving counts in memory; return the report."""
    from datetime import datetime
    from unittest.mock import patch

    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session

    from app.core.database import Base
    from app.data.ingestion.mappings import CANONICAL
    from app.repositories.recipes import list_recipe_candidates
    from app.schemas.constraints import MealSearchConstraints
    from app.services.recommendations import evaluate_recipe, safety_blockers
    from research.culinary_cards.catalog_replay import meal_counts, seed_public
    from research.everyday_sources import second_replay, second_replay_v3
    from research.phase1.snapshot import encoded, load

    baseline = load(second_replay_v3.BASELINE)[0]
    bundle, evidence = test_inputs()
    revised, changes = apply_overlay(bundle, evidence)
    # v1's validation forbids diet tags. The unmodified input was already
    # validated; use its ordinary in-memory promotion for both snapshots.
    extra = {i["name"]: i for i in bundle["reviewed_identities"]}
    with patch.dict(CANONICAL, extra):
        before, _ = second_replay._replay_in_sqlite(baseline, bundle)
        after, _ = second_replay._replay_in_sqlite(baseline, revised)
    before, after = (json.loads(json.dumps(s, default=encoded)) for s in (before, after))
    assert before["ingredients"] == after["ingredients"]
    assert before["recipes"][:927] == after["recipes"][:927]
    for old, new in zip(before["recipes"], after["recipes"], strict=True):
        if old != new:
            old, new = deepcopy(old), deepcopy(new)
            old["tags"] = new["tags"]
            old["import"]["data"]["curation"]["tags"] = new["import"]["data"]["curation"]["tags"]
            assert old == new
    engine = create_engine("sqlite://")
    counts, negative = {}, []
    try:
        Base.metadata.create_all(engine)
        with Session(engine) as session, session.begin():
            seed_public(session, before)
            counts["before"] = meal_counts(session, datetime.fromisoformat(baseline["captured_at"]))
        Base.metadata.drop_all(engine)
        Base.metadata.create_all(engine)
        with Session(engine) as session, session.begin():
            seed_public(session, after)
            counts["after"] = meal_counts(session, datetime.fromisoformat(baseline["captured_at"]))
            rows = {
                (r.import_record.source, r.import_record.external_id): r
                for r in list_recipe_candidates(session)
                if r.import_record
            }
            for external_id, diet, why in [
                ("370553", "vegan", "selected honey; agave is an alternative"),
                ("166836", "vegan", "butter"),
                ("103038", "vegan", "optional sour cream"),
                ("8329", "vegetarian", "unspecified refried beans and cheese"),
                ("howtocook-afde2c6a34186f7e", "vegetarian", "oyster sauce and stock"),
                ("howtocook-92f286f58f84ff0a", "vegetarian", "oyster sauce"),
                ("127011", "vegetarian", "tuna"),
            ]:
                source = "howtocook" if external_id.startswith("howtocook-") else "wikibooks"
                recipe = rows[source, external_id]
                constraint = MealSearchConstraints.model_validate(
                    {"budget": None, "restrictions": [diet]}
                )
                assert evaluate_recipe(recipe, constraint) is None
                negative.append(
                    {
                        "source": source,
                        "external_id": external_id,
                        "restriction": diet,
                        "reason": why,
                        "blockers": sorted(safety_blockers(recipe, constraint)),
                    }
                )
    finally:
        engine.dispose()
    gains = {}
    for diet in ("vegetarian", "vegan"):
        prior, current = (set(counts[side][diet]["ids"]) for side in ("before", "after"))
        assert prior <= current
        gained = current - prior
        gains[diet] = {
            "before": len(prior),
            "after": len(current),
            "gain": len(gained),
            "recipes": [
                {
                    "recipe_id": r["recipe"]["id"],
                    "source": r["import"]["source"],
                    "external_id": r["import"]["external_id"],
                }
                for r in after["recipes"]
                if r["recipe"]["id"] in gained
            ],
        }
    ledger = json.loads(LEDGER.read_text(encoding="utf-8"))
    return {
        "declaration_rows": len(ledger["claims"]),
        "eligible": len(changes),
        "held": sum(not c["add_tags"] for c in ledger["claims"]),
        "chinese_broad_false_positive_lines": len(ledger["broad_chinese_false_positives"]),
        "changes": changes,
        "meal_counts": gains,
        "evaluated_negative_cases": negative,
        "baseline_recipes_and_prices_unchanged": True,
    }


def build_report():
    report = replay()
    ledger = json.loads(LEDGER.read_text(encoding="utf-8"))
    report["held_claims"] = [
        {
            k: c[k]
            for k in (
                "source",
                "external_id",
                "name",
                "original_sha256",
                "revision_url",
                "quotes",
                "supporting_quotes",
                "reason",
                "uncertain_restrictions",
            )
        }
        for c in ledger["claims"]
        if not c["add_tags"]
    ]
    report["false_positive_evidence"] = ledger["broad_chinese_false_positives"]
    report["original_evidence_file_sha256"] = ledger["original_evidence_file_sha256"]
    report["declaration_rows_by_source"] = {
        source: sum(c["source"] == source for c in ledger["claims"])
        for source in sorted({c["source"] for c in ledger["claims"]})
    }
    report["chinese_broad_false_positive_rows"] = len(
        {(c["source"], c["external_id"]) for c in ledger["broad_chinese_false_positives"]}
    )
    report["note"] = (
        "Wikibooks 30168 is tagged vegetarian and vegan but classified as a side, "
        "so it is excluded from default meal counts."
    )
    report["reproduction"] = (
        r"From backend: .venv\Scripts\python.exe -m "
        r"research.everyday_sources.declared_diets --report "
        r"research/everyday_sources/declared-diets-report.json"
    )
    report["ledger"] = "research/everyday_sources/declared-diets.json"
    return report


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    result = json.dumps(build_report(), ensure_ascii=False, indent=2) + "\n"
    if args.report:
        args.report.write_text(result, encoding="utf-8")
    else:
        print(result, end="")
