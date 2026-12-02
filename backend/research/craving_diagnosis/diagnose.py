"""Offline opportunity accounting over consumed AI judgments, never a ranker."""

import argparse
import gzip
import hashlib
import json
from collections import Counter, defaultdict
from io import BytesIO
from pathlib import Path
from statistics import mean

from app.services.semantic import query_status

ROOT = Path(__file__).resolve().parents[1]


def read(path):
    raw = path.read_bytes()
    return json.loads(gzip.decompress(raw) if path.suffix == ".gz" else raw)


def write(path, data):
    raw = (json.dumps(data, indent=2, sort_keys=True) + "\n").encode()
    if path.suffix == ".gz":
        buffer = BytesIO()
        with gzip.GzipFile(fileobj=buffer, mode="wb", filename="", mtime=0) as stream:
            stream.write(raw)
        raw = buffer.getvalue()
    path.write_bytes(raw)


def classes(labels):
    result = {}
    for rid, row in labels.items():
        if len(row) != 4 or any(not 0 <= p <= 1 for p in row) or abs(sum(row) - 1) > 1e-5:
            raise ValueError("Invalid four-class distribution")
        result[int(rid)] = max(range(4), key=lambda i: row[i])
    return result


def opportunity(order, labels, threshold):
    if len(order) != len(set(order)) or not set(labels) <= set(order):
        raise ValueError("Invalid ranking/judgment membership")
    if any(rid not in labels for rid in order[:5]):
        raise ValueError("Top five must be judged; unknown is not a negative")
    positive = {rid for rid, grade in labels.items() if grade <= threshold}
    slots = min(5, len(positive))
    hits = len(set(order[:5]) & positive)
    return {
        "judged": len(labels),
        "unjudged": len(order) - len(labels),
        "observed_positives": len(positive),
        "p5": hits / 5,
        "success5": int(hits > 0),
        "observed_pool_oracle_p5": slots / 5,
        "catalog_oracle_p5_bounds": [
            slots / 5,
            min(5, len(positive) + len(order) - len(labels)) / 5,
        ],
        "observed_capacity_capture": hits / slots if slots else None,
        "observed_positive_counts_at_depth": {
            str(k): len(set(order[:k]) & positive) for k in [5, 10, 20, 50, 80]
        },
    }


def analyze():
    paths = {
        "input": ROOT / "cpu_distillation/input.json.gz",
        "evaluation": ROOT / "cpu_distillation/evaluation.json.gz",
        "trainval": ROOT / "cpu_distillation/teacher-trainval.json.gz",
        "known_item_input": ROOT / "known_item/final-input.json.gz",
        "known_item_output": ROOT / "known_item/final-output.json.gz",
    }
    payload, evaluation, trainval, known_input, known_output = map(read, paths.values())
    queries = {q["id"]: q for q in payload["queries"]}
    rows = []
    for qid, row in sorted(evaluation["results"].items()):
        q = queries[qid]
        labels = classes(row["teacher"]["labels"])
        baseline = row["orders"]["baseline"]
        useful = {rid for rid, grade in labels.items() if grade <= 1}
        rows.append(
            {
                "query_id": qid,
                "group": q["group"],
                "counterfactual": q["counterfactual"],
                "serving_guard": query_status(q["text"]),
                "anchor_grade": "ABCD"[labels[q["anchor_id"]]]
                if q["anchor_id"] in labels
                else "unjudged",
                "systems": {
                    name: {
                        "useful": opportunity(order, labels, 1),
                        "complete": opportunity(order, labels, 0),
                    }
                    for name, order in row["orders"].items()
                },
                "known_useful_in_dense50": len(useful & set(baseline[:50])),
                "known_useful_in_coarse80": len(
                    useful & set(map(int, row["teacher"]["coarse_scores"]))
                ),
                "known_useful_in_verified20": len(useful & set(row["teacher"]["verified_head"])),
            }
        )
    summary = {}
    for name in rows[0]["systems"]:
        summary[name] = {}
        for target in ["useful", "complete"]:
            values = [r["systems"][name][target] for r in rows]
            summary[name][target] = {
                "p5": mean(v["p5"] for v in values),
                "success_queries": sum(v["success5"] for v in values),
                "observed_pool_oracle_p5": mean(v["observed_pool_oracle_p5"] for v in values),
                "no_observed_positive_queries": sum(v["observed_positives"] == 0 for v in values),
                "fewer_than_five_observed_positive_queries": sum(
                    v["observed_positives"] < 5 for v in values
                ),
                "observed_positive_histogram": {
                    str(k): n
                    for k, n in sorted(Counter(v["observed_positives"] for v in values).items())
                },
            }
    prior = Counter()
    anchor_grades = defaultdict(Counter)
    for qid, row in trainval["results"].items():
        q = queries[qid]
        grades = classes(row["labels"])
        prior.update("ABCD"[g] for g in grades.values())
        if q["anchor_id"] in grades:
            anchor_grades[q["split"]].update(["ABCD"[grades[q["anchor_id"]]]])
    known = []
    for q in known_output["results"]:
        origin = q["recipe_id"]
        known.append(
            {
                "id": q["id"],
                "kind": q["kind"],
                "baseline_rank": q["baseline"].index(origin) + 1,
                "gpu_rank": q["verified_full"].index(origin) + 1,
            }
        )
    return {
        "scope": "Consumed synthetic AI judgments; no global absence or human quality claim",
        "inputs_sha256": {k: hashlib.sha256(p.read_bytes()).hexdigest() for k, p in paths.items()},
        "queries": len(rows),
        "recipe_groups": len({r["group"] for r in rows}),
        "judged_pairs": sum(r["systems"]["baseline"]["useful"]["judged"] for r in rows),
        "summary": summary,
        "paired_success": {
            target: dict(
                Counter(
                    f"baseline={r['systems']['baseline'][target]['success5']},gpu={r['systems']['teacher'][target]['success5']}"
                    for r in rows
                )
            )
            for target in ["useful", "complete"]
        },
        "zero_observed_useful_by_counterfactual": {
            str(flag): sum(
                r["counterfactual"] == flag
                and r["systems"]["baseline"]["useful"]["observed_positives"] == 0
                for r in rows
            )
            for flag in [False, True]
        },
        "funnel": {
            stage: {
                "queries_with_observed_useful": sum(r[stage] > 0 for r in rows),
                "observed_useful_pairs": sum(r[stage] for r in rows),
            }
            for stage in [
                "known_useful_in_dense50",
                "known_useful_in_coarse80",
                "known_useful_in_verified20",
            ]
        },
        "trainval_raw_argmax_prior": dict(prior),
        "trainval_anchor_grades": {k: dict(v) for k, v in anchor_grades.items()},
        "serving_guard_counts": dict(
            Counter(query_status(q["text"]) or "semantic" for q in payload["queries"])
        ),
        "known_item": {
            "queries": len(known),
            "serving_guard_counts": dict(
                Counter(query_status(q["text"]) or "semantic" for q in known_input["queries"])
            ),
            "origin_hit_counts": {
                name: {str(k): sum(r[key] <= k for r in known) for k in [1, 5, 10, 20, 50, 80]}
                for name, key in [("baseline", "baseline_rank"), ("gpu", "gpu_rank")]
            },
        },
        "per_query": rows,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = analyze()
    if args.output:
        write(args.output, report)
    print(json.dumps({k: v for k, v in report.items() if k != "per_query"}, indent=2))


if __name__ == "__main__":
    main()
