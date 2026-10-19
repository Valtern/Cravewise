"""Source-complete, post-selection examples, not new relevance judgments."""

import argparse
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

import numpy as np

from app.services.semantic import Encoder, fingerprint
from research.phase1.snapshot import candidates, load
from research.semantic_upgrade.experiment import eligible_orders, write
from research.semantic_upgrade.legacy import query_status, recipe_text
from research.semantic_upgrade.metrics import read
from research.structured_retrieval.culinary import (
    decompose,
    extract,
    facet_score,
    flat_facts,
    serialized,
)
from research.structured_retrieval.experiment import APP, PRIOR, ROOT, WEIGHT, signature


def run(output, model_dir):
    decision = read(output / "selection.json")
    if decision["signature"] != signature(model_dir):
        raise ValueError("Changed frozen structured-retrieval inputs")
    snapshot, sha = load(ROOT.parent / "asian_catalog/catalog_expanded.json.gz")
    recipes = candidates(snapshot)
    by_id = {recipe.id: recipe for recipe in recipes}
    clock = datetime.fromisoformat(snapshot["captured_at"])

    class Frozen(datetime):
        @classmethod
        def now(cls, tz=None):
            return clock.astimezone(tz) if tz else clock.replace(tzinfo=None)

    with patch("app.services.recommendations.datetime", Frozen):
        orders = eligible_orders(recipes, {"all", "meals"})
    ids = sorted(set(orders["all"]))
    position = {rid: index for index, rid in enumerate(ids)}
    index = read(APP / "data/semantic_vectors.json.gz")["vectors"]
    matrix = np.asarray(
        [index[fingerprint(recipe_text(by_id[rid]))] for rid in ids], dtype=np.float32
    )
    encoder = Encoder(model_dir)
    structured = {rid: extract(by_id[rid]) for rid in ids}
    unbound = {rid: flat_facts(by_id[rid]) for rid in ids}
    result = []
    for group in read(PRIOR / "queries-development.json")["groups"]:
        query = group["queries"][0]
        facets = decompose(query["text"])
        dense = matrix @ encoder.encode([query["text"]])[0]
        eligible = orders[group["recipe_scope"]]
        scores = {"baseline": {rid: float(dense[position[rid]]) for rid in eligible}}
        for name, facts, relational in (("flat", unbound, False), ("relational", structured, True)):
            scores[name] = {
                rid: float(dense[position[rid]])
                + WEIGHT * facet_score(facets, facts[rid], relational=relational)[0]
                for rid in eligible
            }
        ranks = {
            name: sorted(eligible, key=lambda rid: -round(values[rid], 6))
            for name, values in scores.items()
        }
        assert all(
            set(rank) == set(eligible) and len(rank) == len(eligible) for rank in ranks.values()
        )
        result.append(
            {
                "group": group["id"],
                "query": query["text"],
                "facets": serialized(facets),
                "serving_guard": query_status(query["text"]),
                "systems": {
                    name: [
                        {
                            "recipe_id": rid,
                            "name": by_id[rid].name,
                            "evidence": recipe_text(by_id[rid]),
                            "facts": serialized(structured[rid]),
                            "score": round(scores[name][rid], 6),
                            "source_url": by_id[rid].import_record.source_url,
                        }
                        for rid in rank[:5]
                    ]
                    for name, rank in ranks.items()
                },
            }
        )
    write(
        output / "expanded-examples.json.gz",
        {
            "snapshot_sha256": sha,
            "scope_counts": {scope: len(values) for scope, values in orders.items()},
            "evidence_class": "Unblinded implementer diagnostics, not new relevance metrics",
            "all_first_english_development_queries": True,
            "examples": result,
        },
        compressed=True,
    )
    print(
        f"Expanded examples: {len(result)}; "
        f"scope counts: { {scope: len(values) for scope, values in orders.items()} }"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT)
    parser.add_argument("--model-dir", type=Path, default=ROOT.parents[1] / ".semantic-model")
    args = parser.parse_args()
    run(args.output, args.model_dir)
