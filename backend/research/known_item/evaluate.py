"""Single-origin retrieval metrics; never treat other recipes as irrelevant gold."""

import argparse
from collections import defaultdict
from pathlib import Path

import numpy as np

from research.semantic_upgrade.experiment import write
from research.semantic_upgrade.metrics import read

SYSTEMS = ["baseline", "verified_full"]
SEED = 20261019


def interval(values, clusters, samples):
    groups = sorted(set(clusters))
    means = np.array(
        [np.mean([v for v, c in zip(values, clusters, strict=True) if c == g]) for g in groups]
    )
    rng = np.random.default_rng(SEED)
    draws = means[rng.integers(len(means), size=(samples, len(means)))].mean(axis=1)
    return np.quantile(draws, [0.025, 0.975]).tolist()


def summarize(rows, system):
    ranks = np.array([r["ranks"][system] for r in rows])
    return {
        **{f"recall@{k}": float(np.mean(ranks <= k)) for k in [1, 5, 10]},
        "mrr": float(np.mean(1 / ranks)),
        "mean_rank": float(np.mean(ranks)),
        "median_rank": float(np.median(ranks)),
        "p90_rank": float(np.quantile(ranks, 0.9)),
        "rank_counts": {
            "1": int(sum(ranks == 1)),
            "2-5": int(sum((ranks > 1) & (ranks <= 5))),
            "6-10": int(sum((ranks > 5) & (ranks <= 10))),
            "11-20": int(sum((ranks > 10) & (ranks <= 20))),
            "21-80": int(sum((ranks > 20) & (ranks <= 80))),
            ">80": int(sum(ranks > 80)),
        },
    }


def evaluate(payload, *, split="final", samples=5000):
    rows, seen = [], set()
    paired_kinds = defaultdict(list)
    for q in payload["results"]:
        if q["split"] != split:
            raise ValueError("Unexpected evaluation split")
        if q["id"] in seen:
            raise ValueError("Duplicate query")
        seen.add(q["id"])
        origin = q["recipe_id"]
        paired_kinds[origin].append(q["kind"])
        baseline = q["baseline"]
        if len(set(baseline)) != len(baseline) or origin not in baseline:
            raise ValueError("Invalid baseline or ineligible source")
        ranks = {}
        for system in SYSTEMS:
            order = q[system]
            if len(order) != len(baseline) or set(order) != set(baseline):
                raise ValueError("Changed feasible membership")
            ranks[system] = order.index(origin) + 1
        if q["applied"] and not {"head", "verifier_head"} <= set(q):
            raise ValueError("Missing stage trace")
        head, checked = q.get("head", []), q.get("verifier_head", [])
        if len(head) != len(set(head)) or len(checked) != len(set(checked)):
            raise ValueError("Duplicate candidate head")
        if not set(checked) <= set(head) <= set(baseline):
            raise ValueError("Invalid stage membership")
        stage = (
            "recovered"
            if ranks["verified_full"] <= 5
            else "guard"
            if q["serving_guard"]
            else "fallback"
            if not q["applied"]
            else "candidate_coverage"
            if origin not in head
            else "coarse_top20"
            if origin not in checked
            else "verifier_ordering"
        )
        rows.append(
            {
                "id": q["id"],
                "recipe_id": origin,
                "kind": q["kind"],
                "category": q["category"],
                "source": q.get("source", "unknown"),
                "ranks": ranks,
                "gpu_failure_stage": stage,
                "baseline_top50": origin in baseline[:50],
                "head_top80": origin in head,
                "verifier_top20": origin in checked,
            }
        )
    if not rows:
        raise ValueError("Empty evaluation")
    if any(sorted(kinds) != ["complex", "vague"] for kinds in paired_kinds.values()):
        raise ValueError("Incomplete paired descriptions")
    clusters = [r["recipe_id"] for r in rows]
    result = {
        "split": split,
        "queries": len(rows),
        "recipe_clusters": len(set(clusters)),
        "evidence": "Single originating recipe only; not general recommendation accuracy",
        "bootstrap": {"unit": "recipe", "samples": samples, "seed": SEED},
        "systems": {s: summarize(rows, s) for s in SYSTEMS},
        "paired": {},
        "stage_coverage": {
            key: float(np.mean([r[key] for r in rows]))
            for key in ["baseline_top50", "head_top80", "verifier_top20"]
        },
        "gpu_outcomes": {
            stage: sum(r["gpu_failure_stage"] == stage for r in rows)
            for stage in [
                "recovered",
                "guard",
                "fallback",
                "candidate_coverage",
                "coarse_top20",
                "verifier_ordering",
            ]
        },
        "per_query": rows,
    }
    for metric in ["recall@1", "recall@5", "recall@10", "mrr"]:
        values = {}
        for system in SYSTEMS:
            values[system] = [
                1 / r["ranks"][system]
                if metric == "mrr"
                else float(r["ranks"][system] <= int(metric.split("@")[1]))
                for r in rows
            ]
            result["systems"][system][metric + "_95"] = interval(values[system], clusters, samples)
        deltas = np.array(values["verified_full"]) - np.array(values["baseline"])
        means = np.array([np.mean(deltas[np.array(clusters) == g]) for g in sorted(set(clusters))])
        rng = np.random.default_rng(SEED)
        null = (means * rng.choice([-1, 1], size=(samples, len(means)))).mean(axis=1)
        result["paired"][metric] = {
            "difference": float(deltas.mean()),
            "bootstrap_95": interval(deltas, clusters, samples),
            "recipe_sign_flip_p_two_sided": float(
                (1 + sum(abs(null) >= abs(means.mean()) - 1e-12)) / (samples + 1)
            ),
        }
    result["subgroups"] = {}
    for key in ["kind", "category", "source"]:
        groups = defaultdict(list)
        for row in rows:
            groups[row[key]].append(row)
        result["subgroups"][key] = {
            group: {
                "queries": len(part),
                "recipes": len({r["recipe_id"] for r in part}),
                "systems": {s: summarize(part, s) for s in SYSTEMS},
            }
            for group, part in sorted(groups.items())
        }
    by_recipe = defaultdict(dict)
    for row in rows:
        by_recipe[row["recipe_id"]][row["kind"]] = row
    if all(set(pair) == {"vague", "complex"} for pair in by_recipe.values()):
        result["complexity"] = {}
        for system in SYSTEMS:
            change = [
                float(p["complex"]["ranks"][system] <= 5) - float(p["vague"]["ranks"][system] <= 5)
                for p in by_recipe.values()
            ]
            result["complexity"][system] = {
                "complex_minus_vague_recall5": float(np.mean(change)),
                "bootstrap_95": interval(change, list(by_recipe), samples),
            }
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--split", choices=["development", "final"], default="final")
    args = parser.parse_args()
    write(
        args.output,
        evaluate(read(args.input), split=args.split),
        compressed=args.output.suffix == ".gz",
    )
