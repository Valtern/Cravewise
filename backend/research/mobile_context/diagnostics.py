"""Separate candidate access from ordering and compute paired uncertainty over cravings."""

import argparse
from pathlib import Path

import numpy as np

from research.cpu_distillation.data import read, write
from research.mobile_context.evaluate import load_grades
from research.mobile_context.trial import HERE, sources
from research.source_choices.sheets import key


def analyze(orders, metrics, grades):
    rng = np.random.default_rng(20261201)
    cases, _ = sources()
    case_ids = [q for q, *_ in cases]
    sampling = rng.integers(0, len(cases), size=(10000, len(cases)))
    details = metrics["cases"]
    paired = {}
    for model in ("rerank", "verifier", "combined"):
        for base in ("ordinary", "experimental", "embed"):
            paired[model + "/" + base] = {}
            for metric in ("useful_first", "useful_hit5", "complete_hit5"):
                delta = np.array(
                    [
                        details[q][model]["observed"][metric] - details[q][base]["observed"][metric]
                        for q in case_ids
                    ]
                )
                limits = np.percentile(delta[sampling].mean(axis=1), [2.5, 97.5])
                paired[model + "/" + base][metric] = [round(float(v), 5) for v in limits]
    coverage = {}
    ranked = {q["id"]: q["orders"] for q in orders["queries"]}
    for metric, good in (("useful", {"C", "U"}), ("complete", {"C"})):
        count = {
            "eligible_requests": 0,
            "known_match_in_eight": 0,
            "known_match_in_reranked_six": 0,
            "known_match_in_combined_five": 0,
            "known_match_only_in_ranks_seven_or_eight_of_reranker": [],
        }
        for q, _, guarded, _ in cases:
            if guarded:
                continue
            count["eligible_requests"] += 1
            row = ranked[q]

            known = {rid for rid in row["embed"] if grades[key(q, rid)] in good}
            head = bool(known)
            six = bool(known.intersection(row["rerank"][:6]))
            count["known_match_in_eight"] += head
            count["known_match_in_reranked_six"] += six
            count["known_match_in_combined_five"] += bool(known.intersection(row["combined"][:5]))
            if head and not six:
                count["known_match_only_in_ranks_seven_or_eight_of_reranker"].append(q)
        coverage[metric] = count
    return {
        "paired_percentile_bootstrap_intervals": paired,
        "guard_bypassed": 15,
        "eight_candidate_coverage": coverage,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("orders", type=Path)
    parser.add_argument("metrics", type=Path)
    args = parser.parse_args()
    result = analyze(read(args.orders), read(args.metrics), load_grades(HERE / "grades.json"))
    write(HERE / "diagnostics.json", result)
