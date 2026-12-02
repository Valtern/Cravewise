"""Recompute request-level results from blinded card grades and preserved full rankings."""

import collections
import hashlib
import json
import statistics
from pathlib import Path

from research.cpu_distillation.data import read
from research.source_choices.sheets import key

ROOT = Path(__file__).parent


def summarize():
    grades = {k: g for k, g, _ in read(ROOT / "grades.json")}
    cross = {k: g for k, g, _ in read(ROOT / "cross-grades.json")}
    cases = {c["id"]: c for c in read(ROOT / "fresh.json")}
    ranks = read(ROOT / "rankings.json.gz")
    rows = ranks["rows"]
    expected = {
        key(row["id"], rid)
        for row in rows
        for mode in ("ordinary", "experimental")
        for rid in row[mode]["order"][:5]
    }
    assert set(grades) == expected and len(cross) == 64
    assert set(cross) == {
        min(
            (
                key(row["id"], rid)
                for rid in set(row["ordinary"]["order"][:5] + row["experimental"]["order"][:5])
            ),
            key=lambda k: hashlib.sha256(("sol-cross-audit/" + k).encode()).hexdigest(),
        )
        for row in rows
    }
    by_case = {}
    for row in rows:
        result = {}
        for mode in ("ordinary", "experimental"):
            order = row[mode]["order"]
            assert sorted(order) == sorted(ranks["eligible"])
            g = [grades[key(row["id"], i)] for i in order[:5]]
            result[mode] = {
                "useful_first": int(g[0] in {"C", "U"}),
                "useful_hit5": int(any(a in {"C", "U"} for a in g)),
                "complete_hit5": int("C" in g),
                "useful_cards": sum(a in {"C", "U"} for a in g),
                "complete_cards": g.count("C"),
                "unknown_cards": g.count("X"),
                "possible_useful_hit5": int(any(a in {"C", "U", "X"} for a in g)),
                "possible_complete_hit5": int(any(a in {"C", "X"} for a in g)),
            }
        by_case[row["id"]] = result
    counts = {}
    for name in ["all", "choice", "clear", "guarded", "uncertain"]:
        subset = [k for k in by_case if name == "all" or cases[k]["class"] == name]
        counts[name] = {
            mode: {
                measure: sum(by_case[k][mode][measure] for k in subset)
                for measure in by_case[subset[0]][mode]
            }
            for mode in ("ordinary", "experimental")
        }
    paired = {}
    for measure in ("useful_first", "useful_hit5", "complete_hit5"):
        changes = [x["experimental"][measure] - x["ordinary"][measure] for x in by_case.values()]
        paired[measure] = {
            "win": changes.count(1),
            "loss": changes.count(-1),
            "tie": changes.count(0),
        }
    agree = sum(grades[k] == v for k, v in cross.items())
    useful_agree = sum((grades[k] in {"U", "C"}) == (v in {"U", "C"}) for k, v in cross.items())
    return {
        "cases": len(rows),
        "unique_cards": len(grades),
        "ai_totals": counts,
        "paired": paired,
        "cross_exact": agree,
        "cross_useful_binary": useful_agree,
        "cross_n": len(cross),
        "label_counts": dict(collections.Counter(grades.values())),
        "seconds": {
            mode: {
                "median": statistics.median(row[mode]["seconds"] for row in rows),
                "p95": sorted(row[mode]["seconds"] for row in rows)[60],
            }
            for mode in ("ordinary", "experimental")
        },
        "per_case": by_case,
    }


if __name__ == "__main__":
    result = summarize()
    (ROOT / "scores.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", "utf-8")
    print(json.dumps({k: v for k, v in result.items() if k not in {"per_case", "ai_totals"}}))
    print(json.dumps(result["ai_totals"]["all"]))
