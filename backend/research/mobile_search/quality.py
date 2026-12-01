"""Validate masked judgments and score the actual handset ranking on three cohorts."""

import argparse
import math
from collections import Counter
from pathlib import Path

from research.cpu_distillation.data import read, write
from research.mobile_search.blind import displayed
from research.mobile_search.prepare import ROOT
from research.source_aware.evaluate import bounds
from research.source_choices.sheets import key

HERE = Path(__file__).parent


def collect(scratch):
    known = {k: g for k, g, _ in read(ROOT / "source_choices/grades.json")}
    extra, checks = {}, []
    for name in ("blind", "extra"):
        mapping = read(scratch / name / "mapping.json")
        files = sorted((scratch / name).glob("grades*.json"))
        seen = set()
        for path in files:
            for opaque, grade, reason in read(path):
                assert opaque not in seen and grade in {"C", "U", "M", "X"} and reason.strip()
                seen.add(opaque)
                k = mapping[opaque]
                if k in known:
                    checks.append([k, known[k], grade, reason])
                else:
                    assert k not in extra
                    extra[k] = [grade, reason]
        assert seen == set(mapping)
    write(HERE / "blind-grades.json", {"novel": extra, "masked_repeats": checks})


def tally(labels):
    return {
        "useful_first": int(labels[0] in ("C", "U")),
        "complete_hit5": int("C" in labels),
        "useful_hit5": int(any(v in ("C", "U") for v in labels)),
        "useful_cards": sum(v in ("C", "U") for v in labels),
        "complete_cards": labels.count("C"),
        "unknown": labels.count("X"),
        "mismatch_first": int(labels[0] == "M"),
    }


def score():
    phone = read(HERE / "phone-orders.json.gz")
    shown = displayed(phone)
    graded = {k: g for k, g, _ in read(ROOT / "source_choices/grades.json")}
    new = read(HERE / "blind-grades.json")
    graded.update({k: v[0] for k, v in new["novel"].items()})
    rows = read(ROOT / "source_choices/rankings.json.gz")["rows"]
    cases = {}
    for row in rows:
        q = row["id"]
        cases[q] = {}
        for name, order in (
            ("ordinary", row["ordinary"]["order"]),
            ("experimental", row["experimental"]["order"]),
            ("phone", shown[q]),
        ):
            cases[q][name] = tally([graded[key(q, i)] for i in order[:5]])
    broad = {
        m: dict(sum_counts(v[m] for v in cases.values()))
        for m in ("ordinary", "experimental", "phone")
    }
    pairs = {}
    for base in ("ordinary", "experimental"):
        pairs[base] = {}
        for metric in ("useful_hit5", "complete_hit5", "useful_first"):
            wins = [q for q, v in cases.items() if v["phone"][metric] > v[base][metric]]
            losses = [q for q, v in cases.items() if v["phone"][metric] < v[base][metric]]
            n = len(wins) + len(losses)
            p = min(
                1, 2 * sum(math.comb(n, i) for i in range(min(len(wins), len(losses)) + 1)) / 2**n
            )
            pairs[base][metric] = {"wins": wins, "losses": losses, "exact_p_two_sided": p}
    consumed = read(ROOT / "cpu_distillation/evaluation.json.gz")["results"]
    older = [
        dict(bounds(phone[q], v["teacher"]["labels"])) for q, v in consumed.items() if q in phone
    ]
    assert len(older) == 48
    frozen = read(ROOT / "known_item/final-output.json.gz")["results"]
    recall = {}
    for mode in ("baseline", "verified_full", "phone"):
        ranks = [
            (phone[q["id"]] if mode == "phone" else q[mode]).index(q["recipe_id"]) + 1
            for q in frozen
        ]
        recall[mode] = {
            "top1": sum(i == 1 for i in ranks),
            "top5": sum(i <= 5 for i in ranks),
            "queries": len(ranks),
        }
    return {
        "broad": broad,
        "cases": cases,
        "pairs": pairs,
        "teacher": dict(sum_counts(older)),
        "known_item": recall,
        "new_pairs_graded": len(new["novel"]),
        "masked_repeat_agreement": [
            sum(a == b for _, a, b, _ in new["masked_repeats"]),
            len(new["masked_repeats"]),
        ],
    }


def sum_counts(items):
    total = Counter()
    for item in items:
        total.update(item)
    return total


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collect", type=Path)
    args = parser.parse_args()
    if args.collect:
        collect(args.collect)
    result = score()
    write(HERE / "quality.json", result)
    for section in ("broad", "known_item", "teacher", "masked_repeat_agreement"):
        print(section, result[section])
