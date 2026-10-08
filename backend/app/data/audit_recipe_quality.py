"""Reproducible source-bound catalog audit; entirely pinned and offline."""

import argparse
import json
import re
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path

from app.data.recipe_quality import review_for

ROOT = Path(__file__).parent


def rule_category(name: str) -> str:
    """A deliberately small title-cue baseline, not the operational policy."""
    for category, pattern in [
        ("component", r"sauce|dressing|marinade|rub|icing|filling|syrup|slurry|seasoning"),
        ("beverage", r"juice|tea|wine|lassi|ayran|eggnog|sangr"),
        ("dessert", r"cake|cookie|mousse|pudding|halwa|cobbler|crumble|ice cream|meringue"),
        ("breakfast", r"omelet|scrambled|waffle|pancake|muffin|oatmeal|cereal"),
        ("side", r"potato|salad|flatbread|steamed.*rice"),
    ]:
        if re.search(pattern, name, re.I):
            return category
    return "main"


def audit() -> dict:
    files = [
        "real_catalog.json",
        "discovery_catalog.json",
        "practical_catalog.json",
        "professional_catalog.json",
    ]
    bundles = [json.loads((ROOT / name).read_text("utf-8")) for name in files]
    rows = [row for bundle in bundles for row in bundle["recipes"]]
    counts, reasons, duplicate_candidates = Counter(), [], defaultdict(list)
    for row in rows:
        data = row["data"]
        review = review_for(data)
        if not review or not data["instructions"].strip() or not data["ingredients"]:
            raise ValueError("Incomplete pinned source/review coverage")
        counts[review["category"]] += 1
        if review["category"] == "incomplete":
            reasons.append({"name": data["name"], "reason": review["reason"]})
        identity = tuple(sorted({i["canonical"] for i in data["ingredients"]}))
        duplicate_candidates[identity].append(data["name"])
    # Deliberately includes ambiguous flatbread, egg butter, filling, dry mix,
    # ingredient-form errors, real soups and simple but useful breakfast dishes.
    cases = [
        0,
        2,
        6,
        8,
        10,
        12,
        20,
        29,
        34,
        39,
        44,
        48,
        51,
        52,
        55,
        59,
        60,
        68,
        70,
        81,
        86,
        94,
        95,
        96,
        99,
        111,
        115,
        117,
        123,
        124,
        138,
        142,
        156,
        170,
        176,
        184,
        186,
        198,
        199,
        202,
        206,
        212,
        223,
        233,
        246,
        266,
        288,
        298,
    ]
    benchmark = []
    for index in cases:
        data = rows[index]["data"]
        review = review_for(data)
        baseline = rule_category(data["name"])
        benchmark.append(
            {
                "name": data["name"],
                "source_hash": data["content_hash"],
                "title_rule": baseline,
                "adjudicated_category": review["category"],
                "reason": review["reason"],
                "rule_would_offer_as_meal": baseline in {"main", "breakfast"},
                "reviewed_meal_suitable": review["category"] in {"main", "breakfast"},
            }
        )
    return {
        "policy": "recipe-quality-v1",
        "offline": True,
        "input_sha256": {
            name: sha256((ROOT / name).read_bytes()).hexdigest()
            for name in [*files, "recipe_quality_reviews.json"]
        },
        "starting_catalog": 300,
        "starting_offered_as_meals": 300,
        "starting_genuine_meals_after_audit": sum(
            review_for(r["data"])["category"] in {"main", "breakfast"} for r in rows[:300]
        ),
        "active_records_after": len(rows),
        "default_meals_after": counts["main"] + counts["breakfast"],
        "browseable_after": len(rows) - counts["incomplete"],
        "categories": dict(sorted(counts.items())),
        "withheld": reasons,
        "new_recipes": len(bundles[-1]["recipes"]),
        "new_canonical_identities": 0,
        "new_ingredient_lines": sum(len(r["data"]["ingredients"]) for r in bundles[-1]["recipes"]),
        "possible_same_ingredient_families": [
            names for names in duplicate_candidates.values() if len(names) > 1
        ],
        "duplicate_action": (
            "Retained source variants; identical ingredient sets alone do not prove "
            "duplicate methods or quantities."
        ),
        "review_benchmark": {
            "cases": len(benchmark),
            "exact_category_agreement": sum(
                c["title_rule"] == c["adjudicated_category"] for c in benchmark
            ),
            "title_rule_false_meal_offers": sum(
                c["rule_would_offer_as_meal"] and not c["reviewed_meal_suitable"] for c in benchmark
            ),
            "title_rule_missed_meals": sum(
                not c["rule_would_offer_as_meal"] and c["reviewed_meal_suitable"] for c in benchmark
            ),
            "method": (
                "Existing Codex conversational AI assisted offline engineering review of pinned "
                "source ingredients and methods. No training or automated AI endpoint. Title rules "
                "flag candidates; final decisions are pinned and source-bound."
            ),
            "limitation": (
                "Internal adjudication comparison, not blinded independent human gold or a "
                "held-out model accuracy estimate. Difficulty/equipment remain heuristic; "
                "no dietary or ingredient authority delegated to AI."
            ),
            "decision": (
                "Keep deterministic metadata at runtime and AI only as an advisory offline "
                "assistant; no autonomous reviewer service adopted."
            ),
            "records": benchmark,
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    result = audit()
    output = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    if args.report:
        args.report.write_text(output, encoding="utf-8")
    else:
        print(output)


if __name__ == "__main__":
    main()
