"""Offline recipe-source audit; identity mapping never depends on costability.

Input is a cache of official TheMealDB letter-page payloads. Only the explicit
CLI --acquire option fetches sources. No database writes, automatic fuzzy mapping
or customer-request hooks live here.
"""

import argparse
import hashlib
import json
import string
from collections import Counter
from datetime import UTC, datetime
from decimal import Decimal
from difflib import SequenceMatcher
from pathlib import Path

from app.core.ingredients import normalize_name
from app.data.ingestion.cli import FetchThrottle, fetch_json
from app.data.ingestion.mappings import CANONICAL
from app.data.ingestion.parsers import parse_meals
from app.data.ingredient_matching import Matcher, normalize_label


def capabilities(recipe: dict, canonical_names: set[str] | None = None) -> dict:
    """Candidate capability, not promotion/rights/restriction approval."""
    items = recipe["ingredients"]
    vocabulary = CANONICAL if canonical_names is None else canonical_names
    identity = bool(items) and all(i.get("canonical") in vocabulary for i in items)
    instructions = isinstance(recipe.get("instructions"), str) and bool(
        recipe["instructions"].strip()
    )
    measures = bool(items) and all(str(i.get("measure") or "").strip() for i in items)
    quantities = bool(items) and all(
        i.get("quantity")
        and i.get("unit") in {"g", "ml", "piece"}
        and Decimal(i["quantity"]) == Decimal(i["quantity"]).quantize(Decimal(".001"))
        for i in items
    )
    malformed = any(issue.startswith("malformed") for issue in recipe.get("issues", []))
    return {
        "identity_complete": identity,
        "instructions_usable": instructions,
        "source_measures_usable": measures,
        "pantry_candidate": identity and instructions and not malformed,
        "budget_quantity_candidate": identity and instructions and quantities and not malformed,
        "promotion_requires_review": True,
    }


def audit(
    payloads: list,
    captured_at: datetime,
    *,
    matcher: Matcher | None = None,
    canonical_names: set[str] | None = None,
) -> dict:
    recipes, parser_report = parse_meals(payloads, captured_at)
    vocabulary = set(CANONICAL) if canonical_names is None else canonical_names
    labels = {i["original"] for r in recipes for i in r["ingredients"]}
    mapped = {
        i["original"]: i["canonical"] if i["canonical"] in vocabulary else None
        for r in recipes
        for i in r["ingredients"]
    }
    exact = {label for label in labels if normalize_name(label) in vocabulary}
    aliases = {label for label in labels if mapped[label] is not None and label not in exact}
    unresolved = labels - exact - aliases
    rows = [
        {
            "id": r["external_id"],
            "name": r["name"],
            "content_hash": r["content_hash"],
            "capabilities": capabilities(r, vocabulary),
            "source_only_lines": sum(not i.get("quantity") for i in r["ingredients"]),
            "unmapped_labels": sorted(
                {i["original"] for i in r["ingredients"] if i["canonical"] not in vocabulary}
            ),
        }
        for r in recipes
    ]
    suggestions, benchmark = {}, {}
    if matcher is not None:
        suggestions = {
            label: matcher.rank(
                label, "recipe", limit=3, rights_reviewed=False, identity_resolved=False
            )
            for label in sorted(unresolved)
        }
        # Reviewed aliases are gold. Separate labels in the frozen training
        # artifact from unseen spellings; no ingredient mutation.
        training_labels = {normalize_label(r["label"]) for r in matcher.rows}
        for group, gold in {
            "seen_aliases": sorted(
                label for label in aliases if normalize_label(label) in training_labels
            ),
            "unseen_aliases": sorted(
                label for label in aliases if normalize_label(label) not in training_labels
            ),
        }.items():
            hits = Counter()
            for label in gold:
                candidates = matcher.rank(label, "recipe", limit=3)["candidates"]
                names = [c["canonical"] for c in candidates]
                target = mapped[label]
                hits["tfidf_top1"] += bool(names and names[0] == target)
                hits["tfidf_top3"] += target in names
                simple = sorted(
                    vocabulary,
                    key=lambda name: (
                        -SequenceMatcher(None, normalize_name(label), name).ratio(),
                        name,
                    ),
                )
                hits["string_top1"] += simple[0] == target
                hits["string_top3"] += target in simple[:3]
            benchmark[group] = {"labels": len(gold), **dict(hits)}
        benchmark["interpretation"] = (
            "Candidate retrieval only; reviewed aliases supply gold identities. Unseen means "
            "label-disjoint from frozen training, not an ingredient holdout. Unresolved "
            "suggestions have no ground truth. No new training or automatic acceptance."
        )
    counts = {
        key: sum(row["capabilities"][key] for row in rows)
        for key in (
            "identity_complete",
            "instructions_usable",
            "source_measures_usable",
            "pantry_candidate",
            "budget_quantity_candidate",
        )
    }
    return {
        "policy": "recipe-capabilities-v1",
        "captured_at": captured_at.isoformat(),
        "source_status": "development/research candidates; no operational activation",
        "parser": parser_report,
        "counts": {
            "recipes": len(rows),
            "unique_labels": len(labels),
            "canonical_vocabulary": len(vocabulary),
            "exact_labels": len(exact),
            "alias_labels": len(aliases),
            "unresolved_labels": len(unresolved),
            **counts,
        },
        "mapped_labels": {label: mapped[label] for label in sorted(exact | aliases)},
        "unresolved_labels": sorted(unresolved),
        "matcher_suggestions": suggestions,
        "matcher_benchmark": benchmark,
        "recipes": rows,
        "catalog_mutations": 0,
        "customer_external_http": 0,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--matcher", action="store_true")
    parser.add_argument(
        "--acquire",
        action="store_true",
        help="Explicitly fetch 26 official development API pages into the cache",
    )
    parser.add_argument(
        "--vocabulary",
        type=Path,
        help="Catalog snapshot with canonical_names; otherwise uses ingestion vocabulary",
    )
    args = parser.parse_args()
    if args.acquire:
        payloads, failures = [], {}
        throttle = FetchThrottle(max_requests=52)
        for letter in string.ascii_lowercase:
            url = f"https://www.themealdb.com/api/json/v1/1/search.php?f={letter}"
            try:
                payloads.append((url, fetch_json(url, throttle=throttle)))
            except ValueError as error:
                failures[letter] = str(error)
        args.cache.write_text(
            json.dumps(
                {
                    "captured_at": datetime.now(UTC).isoformat(),
                    "payloads": payloads,
                    "failures": failures,
                    "http_requests": throttle.requests,
                },
                ensure_ascii=False,
            )
            + "\n",
            encoding="utf8",
        )
    content = args.cache.read_bytes()
    cached = json.loads(content)
    report = audit(
        cached["payloads"],
        datetime.fromisoformat(cached["captured_at"]),
        matcher=Matcher.load() if args.matcher else None,
        canonical_names=set(
            json.loads(args.vocabulary.read_text(encoding="utf8"))["canonical_names"]
        )
        if args.vocabulary
        else None,
    )
    report["input_sha256"] = hashlib.sha256(content).hexdigest()
    if args.vocabulary:
        report["vocabulary_sha256"] = hashlib.sha256(args.vocabulary.read_bytes()).hexdigest()
    report["acquisition_failures"] = cached.get("failures", {})
    args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    print(json.dumps({"counts": report["counts"], "benchmark": report["matcher_benchmark"]}))


if __name__ == "__main__":
    main()
