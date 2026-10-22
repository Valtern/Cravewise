"""Local export analysis; publish only the explicitly redacted publication summary."""

import argparse
import gzip
import json
from collections import Counter
from datetime import UTC, datetime, timedelta
from pathlib import Path

SYSTEMS = ("minilm", "gpu")
GRADES = {"complete", "partial", "not_match", "unjudged"}
CONSENT = "cravewise-human-study-2026-10-20-v1"


def parsed(value):
    return json.loads(value) if isinstance(value, str) else value


def checked_pair(record):
    arms = record["arms"]
    if len(arms) != 2 or {a["system"] for a in arms} != set(SYSTEMS):
        raise ValueError("arms")
    if {a["position"] for a in arms} != {0, 1}:
        raise ValueError("positions")
    if len({a["id"] for a in arms}) != 2:
        raise ValueError("arm_ids")
    feasible = None
    seen = set()
    for arm in arms:
        ranking, delivered = parsed(arm["ranking"]), parsed(arm["delivered"])
        if (
            any(type(rid) is not int for rid in ranking)
            or len(set(ranking)) != len(ranking)
            or delivered != ranking[: len(delivered)]
        ):
            raise ValueError("ranking")
        if feasible is not None and set(ranking) != feasible:
            raise ValueError("feasibility")
        feasible = set(ranking)
        rows = [j for j in record["judgments"] if j["arm_id"] == arm["id"]]
        for row in rows:
            key = (arm["id"], row["recipe_id"])
            rank = row["rank"]
            if (
                key in seen
                or type(rank) is not int
                or not 1 <= rank <= len(ranking)
                or ranking[rank - 1] != row["recipe_id"]
                or row["recipe_id"] not in delivered
                or row["grade"] not in GRADES
            ):
                raise ValueError("judgment")
            seen.add(key)
        for event in parsed(arm["details"]):
            if (
                type(event["rank"]) is not int
                or not 1 <= event["rank"] <= len(ranking)
                or event["recipeId"] not in delivered
                or ranking[event["rank"] - 1] != event["recipeId"]
            ):
                raise ValueError("detail")
        if arm["submitted"]:
            if arm["outcome"] == "none":
                if arm["selected_id"] is not None or arm["selected_rank"] is not None:
                    raise ValueError("none_selection")
            elif not any(
                row["recipe_id"] == arm["selected_id"]
                and row["rank"] == arm["selected_rank"]
                and row["grade"] == arm["outcome"] in {"complete", "partial"}
                for row in rows
            ):
                raise ValueError("selection")
    if any(j["arm_id"] not in {a["id"] for a in arms} for j in record["judgments"]):
        raise ValueError("orphan_judgment")
    gpu = next(a for a in arms if a["system"] == "gpu")
    if parsed(gpu["metadata"]).get("live_inference") is not True:
        raise ValueError("gpu_provenance")
    return {a["system"]: a for a in arms}


def arm_summary(arms, judgments):
    rows = [j for j in judgments if j["arm_id"] in {a["id"] for a in arms}]
    top = [j for j in rows if j["rank"] <= 5 and j["grade"] != "unjudged"]
    positive = [j for j in top if j["grade"] in {"complete", "partial"}]
    ranks = [a["selected_rank"] for a in arms if a["selected_rank"] is not None]
    return {
        "lists": len(arms),
        "selected_top5": sum(rank <= 5 for rank in ranks),
        "selected_any": len(ranks),
        "selected_complete_top5": sum(
            a["outcome"] == "complete" and a["selected_rank"] <= 5 for a in arms
        ),
        "selected_complete_any": sum(a["outcome"] == "complete" for a in arms),
        "selected_ranks": ranks,
        "delivered_depths": [len(parsed(a["delivered"])) for a in arms],
        "detail_events": sum(len(parsed(a["details"])) for a in arms),
        "unique_detail_exposures": sum(
            len({e["recipeId"] for e in parsed(a["details"])}) for a in arms
        ),
        "explicit_grades": dict(Counter(j["grade"] for j in rows)),
        "top5_explicit_grades": len(top),
        "top5_positive_grades": len(positive),
        "top5_complete_grades": sum(j["grade"] == "complete" for j in top),
        "top5_unjudged_slots": sum(min(5, len(parsed(a["delivered"]))) for a in arms) - len(top),
        "lists_with_explicit_positive_top5": len({j["arm_id"] for j in positive}),
        "lists_with_explicit_complete_top5": len(
            {j["arm_id"] for j in top if j["grade"] == "complete"}
        ),
    }


def pair_summary(records):
    arms = [a for record in records for a in record["arms"]]
    judgments = [j for record in records for j in record["judgments"]]
    outcomes = Counter()
    for record in records:
        pair = {a["system"]: a for a in record["arms"]}
        success = [
            pair[system]["selected_rank"] is not None and pair[system]["selected_rank"] <= 5
            for system in SYSTEMS
        ]
        outcomes[
            ("both_fail", "gpu_only", "minilm_only", "both_success")[2 * success[0] + success[1]]
        ] += 1
    return {
        "pairs": len(records),
        "paired_top5": {
            key: outcomes[key] for key in ("both_success", "minilm_only", "gpu_only", "both_fail")
        },
        "systems": {
            system: arm_summary([a for a in arms if a["system"] == system], judgments)
            for system in SYSTEMS
        },
    }


def analyze(manifest, records, validity, *, at=None):
    at = at or datetime.now(UTC)
    people = {p["id"]: p for p in manifest["participants"]}
    withdrawn = {
        w["participant_id"]
        for source in [manifest, *records]
        for w in source.get("withdrawals", [])
    }
    labels = {row["row"]: row["category"] for row in validity["labels"]}
    expected = manifest["searchIds"]
    if len(set(expected)) != len(expected) or len(records) != len(expected):
        raise ValueError("Incomplete/duplicate manifest")
    by_id = {record["searches"][0]["id"]: record for record in records}
    if set(by_id) != set(expected) or len(by_id) != len(records):
        raise ValueError("Export records do not match manifest")
    if (
        len(labels) != len(validity["labels"])
        or set(labels) != {f"S{i + 1:03}" for i in range(len(expected))}
        or any(value not in {"food", "mixed", "non_food"} for value in labels.values())
    ):
        raise ValueError("Incomplete/invalid frozen validity labels")
    retained, paired, reasons = [], [], Counter()
    categories, participant_attempts, states, statuses = Counter(), Counter(), Counter(), Counter()
    annotated, seen_arm_ids = [], set()
    for index, sid in enumerate(expected):
        record = by_id[sid]
        search = record["searches"][0]
        person = people.get(search["participant_id"])
        if (
            person is None
            or person["id"] in withdrawn
            or person["consent_version"] != CONSENT
            or datetime.fromisoformat(person["created"].replace("Z", "+00:00")) + timedelta(days=90)
            <= at
        ):
            reasons["consent_withdrawal_or_retention"] += 1
            continue
        retained.append(record)
        category = labels[f"S{index + 1:03}"]
        categories[category] += 1
        participant_attempts[person["id"]] += 1
        states[search["state"]] += 1
        statuses[search["status"]] += 1
        if search["state"] == "failed":
            reasons["failed"] += 1
        elif search["state"] in {"starting", "preparing"}:
            reasons["preparing"] += 1
        elif search["status"] not in {"semantic", "weak_match"}:
            reasons["guarded"] += 1
        else:
            try:
                checked_pair(record)
                arm_ids = {a["id"] for a in record["arms"]}
                if seen_arm_ids & arm_ids:
                    raise ValueError("reused_arm_ids")
                seen_arm_ids.update(arm_ids)
            except (ValueError, KeyError, TypeError, IndexError) as error:
                reasons["invalid_pairs"] += 1
                reasons[
                    "invalid_"
                    + (str(error) if isinstance(error, ValueError) else type(error).__name__)
                ] += 1
                continue
            if any(not a["submitted"] for a in record["arms"]):
                reasons["incomplete_pairs"] += 1
                continue
            paired.append(record)
            annotated.append((record, category))
    arms = [a for record in retained for a in record["arms"]]
    rows = [j for record in retained for j in record["judgments"]]
    inventory = {
        "manifest_attempts": len(expected),
        "retained_attempts": len(retained),
        "participants": len(participant_attempts),
        "attempts_per_participant": sorted(participant_attempts.values()),
        "training_consented_participants": sum(
            people[pid]["training_consent"] == 1 for pid in participant_attempts
        ),
        "withdrawal_markers": len(withdrawn),
        "completed_searches": sum(bool(r["searches"][0]["completed"]) for r in retained),
        "submitted_lists": sum(bool(a["submitted"]) for a in arms),
        "delivered_exposures": sum(len(parsed(a["delivered"])) for a in arms),
        "distinct_delivered_recipe_ids": len({rid for a in arms for rid in parsed(a["delivered"])}),
        "detail_events": sum(len(parsed(a["details"])) for a in arms),
        "explicit_grades": sum(j["grade"] != "unjudged" for j in rows),
        "unjudged_rows": sum(j["grade"] == "unjudged" for j in rows),
        "grades": dict(Counter(j["grade"] for j in rows)),
        "states": dict(states),
        "statuses": dict(statuses),
        "query_validity": dict(categories),
        "notes": {
            "recipe": sum(bool(j["notes"]) for j in rows),
            "list": sum(bool(a["notes"]) for a in arms),
            "search": sum(bool(r["searches"][0]["overall_notes"]) for r in retained),
        },
        "quarantine_reasons": {
            key: count for key, count in reasons.items() if key.startswith("invalid_")
        },
        **{
            name: reasons[name]
            for name in (
                "failed",
                "preparing",
                "guarded",
                "incomplete_pairs",
                "invalid_pairs",
                "consent_withdrawal_or_retention",
            )
        },
    }
    first_queries, unique = set(), []
    for record in paired:
        search = record["searches"][0]
        key = (
            search["participant_id"],
            " ".join(search["craving"].casefold().split()),
            json.dumps(parsed(search["preferences"]), sort_keys=True),
        )
        if key not in first_queries:
            unique.append(record)
            first_queries.add(key)
    return {
        "evidence_class": (
            "Within-participant descriptive human judgments; "
            "no training or population accuracy claim"
        ),
        "inventory": inventory,
        "all_pairs": pair_summary(paired),
        "food_pairs": pair_summary([r for r, c in annotated if c == "food"]),
        "food_and_mixed_pairs": pair_summary([r for r, c in annotated if c != "non_food"]),
        "first_exact_query_and_constraints_pairs": pair_summary(unique),
        "by_first_system": {
            system: pair_summary(
                [
                    r
                    for r in paired
                    if next(a for a in r["arms"] if a["position"] == 0)["system"] == system
                ]
            )
            for system in SYSTEMS
        },
        "by_participant": [
            pair_summary([r for r in paired if r["searches"][0]["participant_id"] == pid])
            for pid in participant_attempts
        ],
    }


def load_export(path):
    if path.is_dir():
        manifest = json.loads((path / "manifest.json").read_bytes())
        closing = json.loads((path / "closing-manifest.json").read_bytes())
        manifest["withdrawals"] += closing["withdrawals"]
        records = [
            json.loads(gzip.decompress(item.read_bytes()))
            for item in sorted(path.glob("search-*.json.gz"))
        ]
        return manifest, records
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="utf-8") as stream:
        manifest = json.loads(next(stream))
        if manifest.get("format") != "cravewise-study-manifest-v1":
            raise ValueError("Expected researcher manifest")
        records = [json.loads(line) for line in stream if line.strip()]
    return manifest, records


def publication_summary(result):
    """Drop per-person outcomes and event sequences; keep aggregate histograms."""
    result = json.loads(json.dumps(result))
    result.pop("by_participant", None)
    for key, value in result.items():
        groups = value.values() if key == "by_first_system" else [value]
        for group in groups:
            if not isinstance(group, dict) or "systems" not in group:
                continue
            for system in group["systems"].values():
                system["selected_rank_histogram"] = dict(Counter(system.pop("selected_ranks")))
                system["delivered_depth_histogram"] = dict(Counter(system.pop("delivered_depths")))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--export-directory", "--export", required=True, type=Path)
    parser.add_argument("--validity", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    manifest, records = load_export(args.export_directory)
    result = analyze(manifest, records, json.loads(args.validity.read_text(encoding="utf-8")))
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result["inventory"]))


if __name__ == "__main__":
    main()
