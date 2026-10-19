"""Strict pooled top-five evaluation; unknown recipes are never graded zero."""

import argparse
import math
import random
from pathlib import Path

from research.semantic_upgrade.experiment import write
from research.semantic_upgrade.metrics import read


def evaluate(payload, labels, systems, *, samples=5000):
    grades = {}
    for row in labels["judgments"]:
        key = (row["query_id"], row["recipe_id"])
        grade = row["grade"]
        if key in grades or type(grade) is not int or not 0 <= grade <= 3:
            raise ValueError("Duplicate or invalid relevance judgment")
        grades[key] = grade
    selected = {}
    for row in payload["results"]:
        if row["language"] == "en" and row["serving_guard"] is None:
            if row["kind"] != "acceptance":
                selected.setdefault(row["group"], row)
    groups = []
    for group, row in sorted(selected.items()):
        pool = {rid for name in systems for rid in row[name][:5]}
        if any((row["id"], rid) not in grades for rid in pool):
            raise ValueError(f"Unjudged top-five recipe in {group}")
        ideal = sorted((grades[row["id"], rid] for rid in pool), reverse=True)[:5]

        def dcg(values):
            return sum((2**value - 1) / math.log2(i + 2) for i, value in enumerate(values))

        idcg = dcg(ideal)
        metrics = {}
        for name in systems:
            values = [grades[row["id"], rid] for rid in row[name][:5]]
            if len(values) != 5 or len(set(row[name])) != len(row[name]):
                raise ValueError("Incomplete or duplicate ranking")
            metrics[name] = {
                "useful_p5": sum(value >= 2 for value in values) / 5,
                "full_p5": values.count(3) / 5,
                "ndcg5": dcg(values) / idcg if idcg else 0.0,
                "grades": values,
                "top5": row[name][:5],
            }
        groups.append(
            {"group": group, "query_id": row["id"], "text": row["text"], "systems": metrics}
        )
    if not groups:
        raise ValueError("No guard-free English intent groups")
    summary = {
        name: {
            metric: sum(group["systems"][name][metric] for group in groups) / len(groups)
            for metric in ["useful_p5", "full_p5", "ndcg5"]
        }
        for name in systems
    }
    baseline = systems[0]
    rng = random.Random(20261019)
    draws = [[rng.randrange(len(groups)) for _ in groups] for _ in range(samples)]
    differences = {}
    for name in systems[1:]:
        differences[name] = {}
        for metric in ["useful_p5", "full_p5", "ndcg5"]:
            delta = [g["systems"][name][metric] - g["systems"][baseline][metric] for g in groups]
            bootstrap = sorted(sum(delta[i] for i in draw) / len(delta) for draw in draws)
            differences[name][metric] = {
                "mean": sum(delta) / len(delta),
                "bootstrap_95": [bootstrap[int(samples * 0.025)], bootstrap[int(samples * 0.975)]],
                "groups_better": sum(value > 1e-12 for value in delta),
                "groups_worse": sum(value < -1e-12 for value in delta),
                "groups_equal": sum(abs(value) <= 1e-12 for value in delta),
            }
    return {
        "evidence_class": (
            "System-blinded AI relevance assessments; not independent human validation"
        ),
        "groups": len(groups),
        "judged_top5_coverage": 1.0,
        "metric_scope": "First guard-free English request per intent; common top-five pool IDCG",
        "bootstrap": {"samples": samples, "seed": 20261019, "unit": "intent group"},
        "summary": summary,
        "paired_differences": differences,
        "by_group": groups,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ["rankings", "judgments", "output"]:
        parser.add_argument("--" + name, required=True, type=Path)
    parser.add_argument(
        "--systems", nargs="+", default=["baseline", "full_union", "verified_full", "verified_plan"]
    )
    args = parser.parse_args()
    result = evaluate(read(args.rankings), read(args.judgments), args.systems)
    write(args.output, result, compressed=args.output.suffix == ".gz")
    print(result["summary"])
