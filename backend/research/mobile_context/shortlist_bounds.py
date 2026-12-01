"""Bound observed-grade success before knowing how a verifier orders six cards."""

import argparse
from pathlib import Path

from research.cpu_distillation.data import write
from research.mobile_context.evaluate import key, load_grades
from research.mobile_context.trial import CHECK, HEAD, HERE, load_scores, ordered, sources


def hit_bounds(grades, accepted, slots):
    """A hit is unavoidable when omitting all matching cards would leave too few."""
    matches = sum(g in accepted for g in grades)
    return [int(len(grades) - matches < slots), int(matches > 0)]


def analyze(directory):
    rank = load_scores(directory / "rank.jsonl", "rank")
    grades = load_grades(HERE / "grades.json")
    cases, _ = sources()
    result = {}
    for mode in ("verifier", "combined"):
        totals = {"useful_hit5": [0, 0], "complete_hit5": [0, 0]}
        for q, _, guard, embed in cases:
            head = embed[:HEAD]
            if mode == "combined" and not guard:
                head = ordered(head, rank, q, HEAD)
            pool = head[:5] if guard else head[:CHECK]
            labels = [grades[key(q, rid)] for rid in pool]
            for metric, good in (("complete_hit5", {"C"}), ("useful_hit5", {"C", "U"})):
                lo, hi = hit_bounds(labels, good, 5)
                totals[metric][0] += lo
                totals[metric][1] += hi
        result[mode] = totals
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("observations", type=Path)
    p.add_argument("output", type=Path)
    args = p.parse_args()
    write(args.output, analyze(args.observations))
