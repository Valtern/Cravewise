"""Counterfactual scope opportunity using the unchanged in-memory Phase 1 engine."""

import argparse
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

from research.craving_diagnosis.diagnose import ROOT, read, write
from research.known_item.dataset import frozen_catalog
from research.semantic_upgrade.experiment import eligible_orders


def analyze():
    snapshot, digest, recipes, _ = frozen_catalog()
    capture = datetime.fromisoformat(snapshot["captured_at"])

    class Frozen(datetime):
        @classmethod
        def now(cls, tz=None):
            return capture.astimezone(tz) if tz else capture.replace(tzinfo=None)

    with patch("app.services.recommendations.datetime", Frozen):
        orders = eligible_orders(list(recipes.values()), {"all", "meals", "breakfast", "component"})
    queries = read(ROOT / "known_item/final-input.json.gz")["queries"]
    return {
        "catalog_sha256": digest,
        "scope_counts": {k: len(v) for k, v in orders.items()},
        "known_item_origin_survival_queries": {
            k: sum(q["recipe_id"] in v for q in queries) for k, v in orders.items()
        },
        "interpretation": (
            "Counterfactual scope changes, not evidence a user scope was wrong; "
            "every original benchmark request used all."
        ),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    write(args.output, analyze())
    print("Frozen Phase 1 scope accounting complete; no DB, serving or eligibility changes.")


if __name__ == "__main__":
    main()
