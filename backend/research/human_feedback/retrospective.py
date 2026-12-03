"""Measure how much earlier human evidence applies to a later four-arm replay."""

import argparse
from collections import Counter, defaultdict
from datetime import UTC, datetime, timedelta
from pathlib import Path

from app.schemas.constraints import MealSearchConstraints
from app.services.recommendations import evaluate_recipe, request_price_lookup
from research.culinary_cards.compiler import catalog_sources
from research.culinary_cards.evaluate import ARMS
from research.culinary_cards.run_ablation import grade_bounds, read, sha, validate_order, write
from research.human_feedback.analysis import (
    CONSENT,
    checked_pair,
    load_export,
    pair_summary,
    parsed,
)
from research.phase1.snapshot import candidates, load


def retained_records(export_directory, current):
    archived, records = load_export(export_directory)
    if current.get("format") != "cravewise-study-manifest-v1":
        raise ValueError("Expected a current researcher manifest")
    withdrawals = {
        w["participant_id"]
        for source in (archived, current, *records)
        for w in source.get("withdrawals", [])
    }
    cutoff = datetime.now(UTC) - timedelta(days=90)
    allowed = {
        p["id"]
        for p in current["participants"]
        if p["id"] not in withdrawals
        and p["consent_version"] == CONSENT
        and datetime.fromisoformat(p["created"].replace("Z", "+00:00")) > cutoff
    }
    by_id = {r["searches"][0]["id"]: r for r in records}
    if (
        set(by_id) != set(archived["searchIds"])
        or len(by_id) != len(records)
        or len(by_id) != len(archived["searchIds"])
    ):
        raise ValueError("Incomplete historical export")
    live_ids = set(current["searchIds"])
    result = []
    for sid in archived["searchIds"]:
        record = by_id[sid]
        search = record["searches"][0]
        if sid not in live_ids or search["participant_id"] not in allowed:
            continue
        if not search["completed"] or not all(a["submitted"] for a in record["arms"]):
            continue
        checked_pair(record)
        result.append(record)
    return result


def private_cohort(records):
    rows = []
    for i, record in enumerate(records, 1):
        s = record["searches"][0]
        constraints = MealSearchConstraints.model_validate(parsed(s["preferences"]))
        rows.append(
            {
                "id": f"legacy-{i:03}",
                "cluster": s["participant_id"],
                "text": s["craving"],
                "constraints": constraints.model_dump(
                    mode="json", exclude={"limit", "offset", "craving", "search_mode"}
                ),
                "slices": ["previously_collected"],
            }
        )
    return {
        "evidence_class": (
            "Previously collected, consumed two-arm human study; retrospective use only"
        ),
        "rows": rows,
    }


def displayed(document):
    """Fields visible in the historical study recipe list and its details view."""
    keys = (
        "name",
        "recipe_kind",
        "prep_minutes",
        "estimated_additional_cost",
        "instructions",
        "all_ingredients",
    )
    fields = {k: document[k] for k in keys}
    attribution = document.get("attribution")
    fields["attribution"] = (
        {k: attribution[k] for k in ("credit", "source_url", "license_name")}
        if attribution
        else None
    )
    return fields


def matching_labels(record, eligible, constraints, recipes, same_source_ids, date, counts):
    documents = {d["id"]: d for c in record["recipeChunks"] for d in parsed(c["documents"])}
    grades = defaultdict(set)
    for j in record["judgments"]:
        if j["grade"] in {"complete", "partial", "not_match"}:
            grades[j["recipe_id"]].add(j["grade"])
            counts["explicit_historical_exposures"] += 1
    counts["delivered_historical_exposures"] += sum(
        len(parsed(a["delivered"])) for a in record["arms"]
    )
    counts["distinct_graded_query_recipes"] += len(grades)
    lookup = request_price_lookup(date)
    labels = {}
    for rid, observed in grades.items():
        if rid not in eligible or rid not in same_source_ids:
            counts["ineligible_or_different_identity"] += 1
            continue
        if len(observed) != 1:
            counts["conflicting_grades"] += 1
            continue
        recipe = recipes[rid]
        current = evaluate_recipe(recipe, constraints, price_lookup=lookup)
        if current is None:
            raise ValueError("Replay eligibility and regenerated recipe disagree")
        document = current.model_dump(mode="json")
        document["all_ingredients"] = [
            {
                "name": line.ingredient.normalized_name,
                "quantity": str(line.quantity) if line.quantity is not None else None,
                "unit": line.unit,
                "source_measure": line.source_measure,
                "optional": line.is_optional,
            }
            for line in recipe.ingredients
        ]
        if displayed(document) != displayed(documents[rid]):
            counts["changed_display"] += 1
            continue
        labels[rid] = next(iter(observed))
    counts["identical_display_graded_pairs"] += len(labels)
    return labels


def summarize(records, results, original_snapshot, snapshot, *, open_pairs=None):
    cohort = read(results / "cohort.json.gz")
    if cohort != private_cohort(records):
        raise ValueError("Rebuild the replay with the current consented cohort")
    baseline = read(results / "baseline.json.gz")
    cpu = read(results / "cpu-arms.json.gz")
    gpu = read(results / "arm3-checkpoint.json.gz")
    original, original_sha = load(original_snapshot)
    released, release_sha = load(snapshot)
    if not (
        sha(results / "baseline.json.gz")
        == gpu["signature"]["baseline_sha256"]
        == cpu["provenance"]["cpu_arms"]["baseline_sha256"]
        and sha(results / "cohort.json.gz")
        == gpu["signature"]["cohort_sha256"]
        == baseline["provenance"]["cohort_sha256"]
        and release_sha == baseline["provenance"]["snapshot_sha256_uncompressed"]
        and set(gpu["results"]) == {q["id"] for q in cohort["rows"]}
    ):
        raise ValueError("Replay input or completed checkpoint differs")
    original_ids = {s["recipe_id"]: s["source_key"] for s in catalog_sources(original)}
    same_source_ids = {
        s["recipe_id"]
        for s in catalog_sources(released)
        if s["source_key"] and s["source_key"] == original_ids.get(s["recipe_id"])
    }
    recipes = {r.id: r for r in candidates(released)}
    date = datetime.fromisoformat(released["captured_at"])
    counts = Counter()
    bounds = defaultdict(lambda: defaultdict(lambda: defaultdict(lambda: [0, 0])))
    for record, query, base, local in zip(
        records, cohort["rows"], baseline["results"], cpu["results"], strict=True
    ):
        if parsed(record["searches"][0]["metadata"])["catalog_sha256"] != original_sha:
            raise ValueError("Original study catalog differs")
        if any(base[k] != query[k] or local[k] != query[k] for k in ("id", "text", "constraints")):
            raise ValueError("Replay query or preferences differ")
        if (
            base["eligible"] != local["eligible"]
            or base["rankings"]["arm0"] != local["rankings"]["arm0"]
        ):
            raise ValueError("CPU and baseline feasibility or control differs")
        ceiling = gpu["results"][query["id"]]
        orders = {**local["rankings"], "arm3": ceiling["ranking"]}
        labels = matching_labels(
            record,
            set(base["eligible"]),
            MealSearchConstraints(**query["constraints"]),
            recipes,
            same_source_ids,
            date,
            counts,
        )
        witness = "complete" in labels.values()
        counts["queries_with_historical_complete_witness"] += int(witness)
        counts["empty_feasible"] += int(not base["eligible"])
        counts["gpu_applied"] += int(ceiling["applied"])
        pool = {rid for arm in ARMS for rid in orders[arm][:5]}
        counts["pooled_top5_pairs"] += len(pool)
        counts["pooled_top5_pairs_with_matched_grade"] += len(pool.intersection(labels))
        unresolved = set()
        for arm in ARMS:
            order = orders[arm]
            validate_order(base["eligible"], order)
            for group in ("all", "historical_complete_witness") if witness else ("all",):
                for name, limit, accepted in (
                    ("complete_at_5", 5, {"complete"}),
                    ("useful_at_1", 1, {"complete", "partial"}),
                ):
                    low, high = grade_bounds([labels.get(i) for i in order[:limit]], accepted)
                    bounds[group][arm][name][0] += low
                    bounds[group][arm][name][1] += high
                    if low != high:
                        unresolved.update(rid for rid in order[:limit] if rid not in labels)
        counts["distinct_pairs_needed_to_fully_resolve_open_top5_and_top1_metrics"] += len(
            unresolved
        )
        if open_pairs is not None:
            open_pairs.update((query["id"], rid) for rid in unresolved)
    return {
        "scope": (
            "Retrospective diagnostic using previously consumed October two-arm participant "
            "grades; no new labels and no model fitting."
        ),
        "release_snapshot_sha256": sha(snapshot),
        "historical_snapshot_sha256_uncompressed": original_sha,
        "searches": len(records),
        "distinct_casefolded_query_texts": len(
            {q["text"].strip().casefold() for q in cohort["rows"]}
        ),
        "invitation_keys": len({q["cluster"] for q in cohort["rows"]}),
        "same_phase1_membership_across_four_arms": len(records),
        "new_human_ratings": 0,
        "counts": dict(counts),
        "identical_display_grade_bounds": bounds,
        "original_two_arm_selected_top5": pair_summary(records)["paired_top5"],
        "method": (
            "Match the same search, recipe source identity, eligibility and exact study "
            "presentation fields. Collapse identical repeated grades; exclude conflicts, "
            "changed displays, and ungraded positions. Bounds are possible counts, not confidence "
            "intervals. Multiple searches per key; previously examined cohort."
        ),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--export-directory", type=Path, required=True)
    parser.add_argument("--current-manifest", type=Path, required=True)
    parser.add_argument("--results", type=Path, required=True, help="Private replay directory")
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("cohort")
    score = sub.add_parser("score")
    score.add_argument("--original-snapshot", type=Path, required=True)
    score.add_argument("--snapshot", type=Path, required=True)
    score.add_argument("--output", type=Path, required=True, help="Aggregate results only")
    args = parser.parse_args()
    retained = retained_records(args.export_directory, read(args.current_manifest))
    if args.action == "cohort":
        path = args.results / "cohort.json.gz"
        if path.exists():
            raise FileExistsError("Use a new private replay directory")
        write(path, private_cohort(retained))
    else:
        write(args.output, summarize(retained, args.results, args.original_snapshot, args.snapshot))
