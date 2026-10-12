"""Pin the protocol's controlled inputs, without consulting result counts."""

import json
from collections import Counter
from itertools import product

from research.phase1.oracle import Oracle
from research.phase1.snapshot import ROOT, load


def build(data):
    oracle = Oracle(data)
    frequency = Counter(
        oracle.name(line)
        for row in data["recipes"]
        for line in row["lines"]
        if not line["is_optional"]
    )
    pantries = {
        "empty": [],
        "proposal": ["rice", "egg", "onion", "soy sauce"],
        "staples": [
            "water",
            "salt",
            "black pepper",
            "cooking oil",
            "plain flour",
            "sugar",
            "egg",
            "milk",
            "onion",
            "garlic",
            "rice",
            "soy sauce",
        ],
        "common32": sorted(frequency, key=lambda n: (-frequency[n], n))[:32],
    }
    profiles = {
        "none": ([], []),
        "vegetarian": (["vegetarian"], []),
        "combined": (["seafood", "dairy"], ["garlic"]),
    }
    budgets = [None, 0, 50, 100, 300, 1000]
    cases = []
    for (pantry, names), budget, (profile, (restrictions, excluded)) in product(
        pantries.items(), budgets, profiles.items()
    ):
        cases.append(
            {
                "id": f"core-{pantry}-{budget}-{profile}",
                "group": "core",
                "pantry_level": pantry,
                "budget": budget,
                "available_ingredients": names,
                "restrictions": restrictions,
                "excluded_ingredients": excluded,
                "recipe_scope": "meals",
                "cook_now": False,
            }
        )
    for (pantry, names), budget in product(pantries.items(), budgets):
        cases.append(
            {
                "id": f"cook-{pantry}-{budget}",
                "group": "cook",
                "pantry_level": pantry,
                "budget": budget,
                "available_ingredients": names,
                "cook_now": True,
            }
        )
    casserole = next(
        r for r in data["recipes"] if r["recipe"]["name"] == "Green Bean and Rice Casserole"
    )
    exact = sorted(oracle.name(line) for line in casserole["lines"] if not line["is_optional"])
    targeted = [
        ("complete-casserole", {"available_ingredients": exact, "cook_now": True}),
        (
            "missing-water",
            {"available_ingredients": [n for n in exact if n != "water"], "cook_now": True},
        ),
        (
            "fresh-is-not-canned",
            {
                "available_ingredients": ["tomato" if n == "canned tomato" else n for n in exact],
                "cook_now": True,
            },
        ),
        (
            "unknown-identity",
            {"available_ingredients": ["unknown test ingredient"], "cook_now": True},
        ),
        ("components-explicit", {"recipe_scope": "component"}),
        ("all-explicit", {"recipe_scope": "all"}),
        ("dessert-restricted", {"recipe_scope": "dessert", "restrictions": ["egg", "dairy"]}),
        (
            "complete-but-excluded",
            {
                "available_ingredients": exact,
                "excluded_ingredients": ["canned tomato"],
                "cook_now": True,
            },
        ),
    ]
    for name, values in targeted:
        cases.append(
            {
                "id": "target-" + name,
                "group": "target",
                "pantry_level": "target",
                "budget": None,
                **values,
            }
        )
    return {
        "version": "phase1-scenarios-v1",
        "pantries": pantries,
        "required_frequency": [
            list(item) for item in sorted(frequency.items(), key=lambda x: (-x[1], x[0]))
        ],
        "cases": cases,
    }


if __name__ == "__main__":
    data, _ = load()
    (ROOT / "scenarios.json").write_text(json.dumps(build(data), indent=2) + "\n", encoding="utf-8")
