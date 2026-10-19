"""Pooled blinded-AI relevance metrics, with intent-group paired uncertainty."""

import argparse
import gzip
import hashlib
import json
import math
from collections import defaultdict
from pathlib import Path

import numpy as np


def read(path: Path):
    raw = path.read_bytes()
    return json.loads(gzip.decompress(raw) if path.suffix == ".gz" else raw)


def ranking_metrics(ranking: list[int], grades: dict[int, int]) -> dict:
    if any(rid not in grades for rid in ranking[:10]):
        raise ValueError("Every top-ten result must have a blinded judgment")
    if any(type(grade) is not int or not 0 <= grade <= 3 for grade in grades.values()):
        raise ValueError("Invalid relevance grade")
    gains = [grades[rid] for rid in ranking[:5]]
    dcg = sum((2**grade - 1) / math.log2(position + 2) for position, grade in enumerate(gains))
    ideal = sum(
        (2**grade - 1) / math.log2(position + 2)
        for position, grade in enumerate(sorted(grades.values(), reverse=True)[:5])
    )
    return {
        "ndcg5": dcg / ideal if ideal else 0.0,
        "precision5": sum(grade >= 2 for grade in gains) / 5,
        "full_match_precision5": sum(grade == 3 for grade in gains) / 5,
        "mrr10": next((1 / (i + 1) for i, rid in enumerate(ranking[:10]) if grades[rid] >= 2), 0.0),
    }


def evaluate(rankings: dict, labels: dict) -> dict:
    judgments = labels["judgments"]
    keyed = {(row["group"], row["recipe_id"]): row for row in judgments}
    if len(keyed) != len(judgments):
        raise ValueError("Duplicate blinded judgment")
    if labels.get("systems_and_rankings_inspected") or labels.get("held_out_inspected"):
        raise ValueError("Assessor blinding metadata does not match the protocol")
    systems = rankings["systems"]
    if len(systems) != len(set(systems)) or not systems or "minilm_current" not in systems:
        raise ValueError("Invalid experimental system list")
    query_ids, group_ids = set(), defaultdict(set)
    for query in rankings["results"]:
        if query["id"] in query_ids:
            raise ValueError("Duplicate result query")
        query_ids.add(query["id"])
        group_ids[query["group"]].add(query["id"])
        if set(query["rankings"]) != set(systems):
            raise ValueError("Incomplete experimental system rankings")
        reference_ids = set(query["rankings"][systems[0]])
        if any(set(ranking) != reference_ids for ranking in query["rankings"].values()):
            raise ValueError("Experimental rankings disagree on the eligible set")
    for row in judgments:
        overrides = row.get("query_grades", {})
        if (
            row["group"] not in group_ids
            or not isinstance(overrides, dict)
            or not set(overrides) <= group_ids[row["group"]]
            or any(type(grade) is not int or not 0 <= grade <= 3 for grade in overrides.values())
        ):
            raise ValueError("Invalid or unknown query-specific relevance grade")
        grade = row["grade_0_to_3"]
        if type(grade) is not int or not 0 <= grade <= 3:
            raise ValueError("Invalid default relevance grade")
    results, grouped = [], defaultdict(lambda: defaultdict(list))
    for query in rankings["results"]:
        grades = {
            rid: row.get("query_grades", {}).get(query["id"], row["grade_0_to_3"])
            for (group, rid), row in keyed.items()
            if group == query["group"]
        }
        row = {
            "id": query["id"],
            "group": query["group"],
            "language": query["language"],
            "kind": query["kind"],
            "best_pooled_grade": max(grades.values(), default=0),
            "systems": {},
        }
        for system in systems:
            ranking = query["rankings"][system]
            if len(ranking) != query["eligible"] or len(set(ranking)) != len(ranking):
                raise ValueError("Ranking cardinality is not the complete eligible set")
            row["systems"][system] = ranking_metrics(ranking, grades)
            grouped[query["group"]][system].append(row["systems"][system])
        results.append(row)
    group_scores = {
        group: {
            system: {metric: float(np.mean([r[metric] for r in rows])) for metric in rows[0]}
            for system, rows in values.items()
        }
        for group, values in grouped.items()
    }
    metrics = next(iter(next(iter(group_scores.values())).values())).keys()
    macro = {
        system: {
            metric: float(np.mean([row[system][metric] for row in group_scores.values()]))
            for metric in metrics
        }
        for system in systems
    }
    baseline, intervals = "minilm_current", {}
    rng = np.random.default_rng(20261014)
    group_ids = sorted(group_scores)
    samples = rng.integers(0, len(group_ids), size=(10000, len(group_ids)))
    for system in systems:
        differences = np.asarray(
            [
                group_scores[g][system]["ndcg5"] - group_scores[g][baseline]["ndcg5"]
                for g in group_ids
            ]
        )
        interval = np.quantile(differences[samples].mean(axis=1), [0.025, 0.975])
        intervals[system] = {
            "paired_ndcg5_difference": float(differences.mean()),
            "intent_group_bootstrap_95_percent_interval": interval.tolist(),
        }
    subgroups = {}
    for dimension in ("language", "kind"):
        subgroups[dimension] = {}
        for value in sorted({q[dimension] for q in results}):
            selected = [q for q in results if q[dimension] == value]
            subgroups[dimension][value] = {
                "queries": len(selected),
                "systems": {
                    system: {
                        metric: float(np.mean([q["systems"][system][metric] for q in selected]))
                        for metric in metrics
                    }
                    for system in systems
                },
            }
    return {
        "policy": "pooled-blinded-ai-intent-groups-v1",
        "split": rankings["split"],
        "evidence_class": labels["evidence_class"],
        "queries": len(results),
        "intent_groups": len(group_ids),
        "judged_pairs": len(judgments),
        "primary_aggregation": "Equal intent-group weight; paraphrases averaged within group",
        "precision_relevance_threshold": 2,
        "ndcg_gain": "2^grade - 1; grades0..3",
        "queries_without_positive_pooled_evidence": sum(
            q["best_pooled_grade"] == 0 for q in results
        ),
        "queries_without_useful_pooled_matches": sum(q["best_pooled_grade"] < 2 for q in results),
        "macro": macro,
        "paired_intervals_vs_current_minilm": intervals,
        "subgroups_query_means": subgroups,
        "group_scores": group_scores,
        "query_scores": results,
        "limitations": "AI judgments, not independent human relevance. Pooled ideal DCG uses "
        "judged top-ten union, not exhaustive catalog relevance. Bootstrap reflects intent-group "
        "sampling conditional on these judgments; small language subgroups are exploratory. "
        "MRR is censored at10.",
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rankings", type=Path, required=True)
    parser.add_argument("--pool", type=Path, required=True)
    parser.add_argument("--judgments", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    labels = read(args.judgments)
    if hashlib.sha256(args.pool.read_bytes()).hexdigest() != labels["input_gzip_sha256"]:
        raise ValueError("Blinded judgments are not bound to this pool")
    expected = {(row["group"], row["recipe_id"]) for row in read(args.pool)}
    actual = {(row["group"], row["recipe_id"]) for row in labels["judgments"]}
    if expected != actual:
        raise ValueError("Incomplete blinded pool judgments")
    report = evaluate(read(args.rankings), labels)
    report["artifact_sha256"] = {
        name: hashlib.sha256(path.read_bytes()).hexdigest()
        for name, path in (
            ("rankings", args.rankings),
            ("pool", args.pool),
            ("judgments", args.judgments),
        )
    }
    args.output.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(
        json.dumps(
            {
                k: report[k]
                for k in (
                    "split",
                    "queries",
                    "intent_groups",
                    "judged_pairs",
                    "queries_without_positive_pooled_evidence",
                    "queries_without_useful_pooled_matches",
                    "macro",
                    "limitations",
                )
            },
            indent=2,
        )
    )
