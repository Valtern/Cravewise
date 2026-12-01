"""Evaluate broad-cohort mobile rankings against frozen source-choice judgments.

Usage:
    python backend/research/mobile_context/evaluate.py scores.json --output metrics.json
    Add --grades grades.json to include newly adjudicated cards.

The report contains observed grade counts and sensitivity bounds. If any displayed
card is ungraded, definitive paired comparisons are withheld and the exit code is 2.
"""

import argparse
import gzip
import hashlib
import json
import math
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CANDIDATES = ("embed", "rerank", "verifier", "combined")
BASELINES = ("ordinary", "experimental")
MODELS = BASELINES + CANDIDATES
PROTECTED = {
    "f33",
    "f34",
    "f35",
    "f36",
    "f37",
    "f38",
    "f39",
    "f40",
    "f41",
    "f42",
    "f43",
    "f44",
    "f45",
    "f46",
    "f63",
}
GRADES = {"C", "U", "M", "X"}
METRICS = (
    "useful_first",
    "useful_hit5",
    "complete_hit5",
    "useful_cards",
    "complete_cards",
    "unknown_cards",
    "mismatch_first",
    "complete_first",
)


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON object key: {key!r}")
        result[key] = value
    return result


def read_json(path):
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="utf-8") as stream:
        return json.load(stream, object_pairs_hook=unique_object)


def key(query_id, recipe_id):
    value = f"choice-review-v1/{query_id}/{recipe_id}".encode()
    return hashlib.sha256(value).hexdigest()[:12]


def add_grade(grades, item_key, value, source):
    if not isinstance(item_key, str) or not re.fullmatch(r"[0-9a-f]{12}", item_key):
        raise ValueError(f"{source}: invalid source_choices key {item_key!r}")
    if isinstance(value, list):
        if len(value) != 2 or not isinstance(value[1], str):
            raise ValueError(f"{source}: expected [grade, reason] for {item_key}")
        value = value[0]
    if not isinstance(value, str) or value not in GRADES:
        raise ValueError(f"{source}: invalid grade for {item_key}: {value!r}")
    if item_key in grades and grades[item_key] != value:
        raise ValueError(f"{source}: conflicting existing grade for {item_key}")
    grades[item_key] = value


def load_grades(extra_path):
    grades = {}
    source_path = ROOT / "source_choices" / "grades.json"
    blind_path = ROOT / "mobile_search" / "blind-grades.json"

    for item in read_json(source_path):
        if not isinstance(item, list) or len(item) != 3:
            raise ValueError(f"{source_path}: expected [key, grade, reason]")
        item_key, grade, reason = item
        add_grade(grades, item_key, [grade, reason], str(source_path))

    blind = read_json(blind_path)
    if not isinstance(blind, dict) or not isinstance(blind.get("novel"), dict):
        raise ValueError(f"{blind_path}: expected a novel-grade mapping")
    for item_key, value in blind["novel"].items():
        add_grade(grades, item_key, value, str(blind_path))

    if extra_path is not None:
        extra = read_json(extra_path)
        if not isinstance(extra, dict):
            raise ValueError(f"{extra_path}: expected a grade mapping")
        for item_key, value in extra.items():
            add_grade(grades, item_key, value, str(extra_path))
    return grades


def validate_order(order, universe, description):
    if not isinstance(order, list) or len(order) < 5:
        raise ValueError(f"{description}: expected at least five recipe IDs")
    if any(type(recipe_id) is not int for recipe_id in order):
        raise ValueError(f"{description}: all recipe IDs must be integers")
    if len(set(order)) != len(order):
        raise ValueError(f"{description}: recipe IDs must be unique")
    if any(recipe_id not in universe for recipe_id in order):
        raise ValueError(f"{description}: recipe ID outside frozen universe")
    return order


def binary_bounds(labels, accepted, first=False):
    relevant = labels[:1] if first else labels
    lower = int(any(label in accepted for label in relevant))
    upper = int(lower or any(label is None or label == "X" for label in relevant))
    return lower, upper


def card_bounds(labels, accepted):
    lower = sum(label in accepted for label in labels)
    upper = lower + sum(label is None or label == "X" for label in labels)
    return lower, upper


def tally(labels):
    useful = {"C", "U"}
    complete = {"C"}
    mismatch = {"M"}
    bounds = {
        "useful_first": binary_bounds(labels, useful, first=True),
        "useful_hit5": binary_bounds(labels, useful),
        "complete_hit5": binary_bounds(labels, complete),
        "useful_cards": card_bounds(labels, useful),
        "complete_cards": card_bounds(labels, complete),
        "unknown_cards": (
            labels.count("X"),
            labels.count("X") + labels.count(None),
        ),
        "mismatch_first": binary_bounds(labels, mismatch, first=True),
        "complete_first": binary_bounds(labels, complete, first=True),
    }
    return {
        "observed": {name: limits[0] for name, limits in bounds.items()},
        "bounds": {
            name: {"lower": limits[0], "upper": limits[1]} for name, limits in bounds.items()
        },
        "ungraded_cards": labels.count(None),
        "explicit_unknown_cards": labels.count("X"),
    }


def exact_p(wins, losses):
    count = wins + losses
    return min(
        1.0,
        2 * sum(math.comb(count, i) for i in range(min(wins, losses) + 1)) / 2**count,
    )


def load_cases(score_path):
    rankings_path = ROOT / "source_choices" / "rankings.json.gz"
    fresh_path = ROOT / "source_choices" / "fresh.json"
    rankings = read_json(rankings_path)
    fresh = read_json(fresh_path)
    scores = read_json(score_path)

    eligible = rankings["eligible"]
    if (
        not isinstance(eligible, list)
        or not eligible
        or any(type(recipe_id) is not int for recipe_id in eligible)
        or len(set(eligible)) != len(eligible)
    ):
        raise ValueError("Frozen eligible universe must contain unique integer IDs")
    universe = set(eligible)

    def by_id(rows, description):
        if not isinstance(rows, list):
            raise ValueError(f"{description}: expected a list")
        result = {}
        for row in rows:
            if not isinstance(row, dict) or not isinstance(row.get("id"), str) or not row["id"]:
                raise ValueError(f"{description}: each row needs a nonempty string ID")
            query_id = row["id"]
            if query_id in result:
                raise ValueError(f"{description}: duplicate query ID {query_id}")
            result[query_id] = row
        return result

    frozen = by_id(rankings["rows"], str(rankings_path))
    queries = by_id(fresh, str(fresh_path))
    if not isinstance(scores, dict):
        raise ValueError("Scores must be a JSON object containing queries")
    supplied = by_id(scores.get("queries"), str(score_path))
    if len(frozen) != 64 or set(frozen) != set(queries) or set(frozen) != set(supplied):
        raise ValueError("Scores, frozen rankings, and fresh queries must have the same 64 IDs")
    if not PROTECTED <= set(frozen):
        raise ValueError("The frozen cohort does not contain all 15 protected query IDs")

    cases = {}
    for query_id in sorted(frozen):
        row = frozen[query_id]
        orders = {}
        for model in BASELINES:
            orders[model] = validate_order(row[model]["order"], universe, f"{query_id}/{model}")
        supplied_orders = supplied[query_id].get("orders")
        if not isinstance(supplied_orders, dict):
            raise ValueError(f"{query_id}: expected an orders object")
        for model in CANDIDATES:
            orders[model] = validate_order(
                supplied_orders.get(model), universe, f"{query_id}/{model}"
            )
            if query_id in PROTECTED:
                candidate = orders[model]
                if candidate != orders["ordinary"][: len(candidate)]:
                    raise ValueError(f"{query_id}/{model}: protected order differs from ordinary")
        cases[query_id] = {model: orders[model][:5] for model in MODELS}
    return cases


def evaluate(cases, grades):
    missing = set()
    details = {}
    totals = {
        model: {
            "observed": {metric: 0 for metric in METRICS},
            "bounds": {metric: {"lower": 0, "upper": 0} for metric in METRICS},
            "ungraded_cards": 0,
            "explicit_unknown_cards": 0,
        }
        for model in MODELS
    }

    for query_id, orders in cases.items():
        details[query_id] = {}
        for model, order in orders.items():
            keys = [key(query_id, recipe_id) for recipe_id in order]
            labels = [grades.get(item_key) for item_key in keys]
            missing.update(
                item_key for item_key, label in zip(keys, labels, strict=True) if label is None
            )
            result = tally(labels)
            details[query_id][model] = {
                "top5": order,
                "keys": keys,
                "grades": labels,
                **result,
            }
            total = totals[model]
            for metric in METRICS:
                total["observed"][metric] += result["observed"][metric]
                for bound in ("lower", "upper"):
                    total["bounds"][metric][bound] += result["bounds"][metric][bound]
            total["ungraded_cards"] += result["ungraded_cards"]
            total["explicit_unknown_cards"] += result["explicit_unknown_cards"]

    pairs = None
    if not missing:
        pairs = {}
        for model in MODELS:
            comparisons = {}
            for baseline in ("ordinary", "experimental", "embed", "rerank"):
                if model == baseline:
                    continue
                comparisons[baseline] = {}
                for metric in (
                    "useful_first",
                    "useful_hit5",
                    "complete_hit5",
                    "complete_first",
                    "mismatch_first",
                ):
                    wins, losses = [], []
                    for query_id, results in details.items():
                        current = results[model]["observed"][metric]
                        reference = results[baseline]["observed"][metric]
                        # Lower mismatch is better; other listed metrics are higher-is-better.
                        difference = (
                            reference - current
                            if metric == "mismatch_first"
                            else current - reference
                        )
                        if difference > 0:
                            wins.append(query_id)
                        elif difference < 0:
                            losses.append(query_id)
                    comparisons[baseline][metric] = {
                        "wins": wins,
                        "losses": losses,
                        "exact_p_two_sided": exact_p(len(wins), len(losses)),
                    }
            pairs[model] = comparisons

    return {
        "cohort": "broad",
        "queries": len(cases),
        "protected_query_ids": sorted(PROTECTED),
        "definitive_grade_counts_available": not missing,
        "metric_notes": {
            "grades": "C=complete, U=useful, M=mismatch, X=explicitly unknown; null=ungraded.",
            "observed": "Counts use recorded grades; X is not counted as C, U, or M.",
            "bounds": (
                "For usefulness, completeness, and mismatch, X and ungraded cards may "
                "either satisfy or fail the metric. Unknown-card bounds count explicit X "
                "as the lower bound and add ungraded cards to the upper bound."
            ),
            "complete_first": "Proxy: the first card has a C grade.",
            "mismatch_first": (
                "Proxy: the first card has an M grade. M does not identify a particular "
                "essential error and is not a direct count of essential errors."
            ),
            "pairs": (
                "Wins and losses compare observed binary grade outcomes; lower is better "
                "only for mismatch_first. The exact two-sided discordance p-value uses a "
                "binomial sign test. X is treated as not meeting the observed criterion, "
                "so these comparisons do not resolve uncertainty in X grades."
            ),
        },
        "missing_keys": sorted(missing),
        "models": totals,
        "pairs": pairs,
        "cases": details,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scores", type=Path)
    parser.add_argument("--grades", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    protected_paths = {
        args.scores.resolve(),
        (ROOT / "source_choices" / "rankings.json.gz").resolve(),
        (ROOT / "source_choices" / "fresh.json").resolve(),
        (ROOT / "source_choices" / "grades.json").resolve(),
        (ROOT / "mobile_search" / "blind-grades.json").resolve(),
    }
    if args.grades is not None:
        protected_paths.add(args.grades.resolve())
    if args.output.resolve() in protected_paths:
        parser.error("--output must not overwrite an input file")

    try:
        cases = load_cases(args.scores)
        grades = load_grades(args.grades)
        report = evaluate(cases, grades)
        with args.output.open("w", encoding="utf-8") as stream:
            json.dump(report, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.exit(1, f"Evaluation failed: {exc}\n")

    if report["missing_keys"]:
        print(
            f"Definitive comparisons withheld: {len(report['missing_keys'])} "
            f"distinct keys need grades; see {args.output}",
            file=sys.stderr,
        )
        return 2
    return 0


if __name__ == "__main__":
    # Small checks for the exact test and the distinction between X and missing.
    assert exact_p(0, 0) == 1.0
    assert exact_p(3, 0) == 0.25
    assert tally(["X", None, "M", "U", "C"])["ungraded_cards"] == 1
    assert tally(["X", None, "M", "U", "C"])["explicit_unknown_cards"] == 1
    sys.exit(main())
