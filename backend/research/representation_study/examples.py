"""Post-selection development examples on the expanded catalog; no fresh qrels."""

import argparse
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

import numpy as np

from app.services.semantic import Encoder, fingerprint, query_status
from research.phase1.snapshot import candidates, load
from research.representation_study.representations import (
    fit_all_but_top,
    transform,
    views,
)
from research.representation_study.study import (
    PRIOR,
    ROOT,
    SNAPSHOT,
    encode_cached,
    signatures,
)
from research.semantic_upgrade.experiment import eligible_orders, write
from research.semantic_upgrade.metrics import read


def run(output, cache_path, model_dir):
    decision = read(output / "selection.json")
    if decision["input_sha256"] != signatures(model_dir):
        raise ValueError("Changed study inputs; refuse post-selection examples")
    snapshot, snapshot_hash = load(SNAPSHOT)
    recipes = candidates(snapshot)
    by_id = {recipe.id: recipe for recipe in recipes}
    capture = datetime.fromisoformat(snapshot["captured_at"])

    class Frozen(datetime):
        @classmethod
        def now(cls, tz=None):
            return capture.astimezone(tz) if tz else capture.replace(tzinfo=None)

    with patch("app.services.recommendations.datetime", Frozen):
        orders = eligible_orders(recipes, {"all", "meals"})
    ids = sorted(set(orders["all"]))
    documents = {rid: views(by_id[rid]) for rid in ids}
    index = read(ROOT.parents[1] / "app/data/semantic_vectors.json.gz")["vectors"]
    baseline = np.asarray(
        [index[fingerprint(documents[rid]["baseline"])] for rid in ids], dtype=np.float32
    )
    encoder = Encoder(model_dir)
    cache = read(cache_path)["vectors"]
    chosen = decision["chosen_system"]
    if chosen == "all_but_top":
        # Corpus fit changes only because the frozen expanded snapshot is used;
        # this example set is explicitly not a confirmatory retrieval metric.
        mean, axis, _ = fit_all_but_top(baseline)
        challenger = transform(baseline, mean, axis)
    else:
        challenger = encode_cached(encoder, [documents[rid][chosen] for rid in ids], cache)
    positions = {rid: i for i, rid in enumerate(ids)}
    groups = read(PRIOR / "queries-development.json")["groups"]
    examples = []
    # Report every first English development query to avoid cherry-picking.
    for group in groups:
        query = group["queries"][0]
        q = encode_cached(encoder, [query["text"]], cache)[0]
        scores = {
            "baseline": baseline @ q,
            chosen: challenger @ (transform([q], mean, axis)[0] if chosen == "all_but_top" else q),
        }
        ranks = {
            name: sorted(
                orders[group["recipe_scope"]],
                key=lambda rid: -round(float(score[positions[rid]]), 6),
            )
            for name, score in scores.items()
        }
        assert set(ranks["baseline"]) == set(ranks[chosen])
        examples.append(
            {
                "group": group["id"],
                "query": query["text"],
                "serving_guard": query_status(query["text"]),
                "scope": group["recipe_scope"],
                "systems": {
                    name: [
                        {
                            "id": rid,
                            "name": by_id[rid].name,
                            "score": round(float(scores[name][positions[rid]]), 6),
                            "evidence": documents[rid]["baseline"],
                            "encoded_text": documents[rid][
                                "baseline" if name in {"baseline", "all_but_top"} else chosen
                            ],
                            "source_url": by_id[rid].import_record.source_url,
                        }
                        for rid in ranking[:5]
                    ]
                    for name, ranking in ranks.items()
                },
            }
        )
    write(
        output / "expanded-examples.json.gz",
        {
            "evidence_class": (
                "Unblinded implementer qualitative diagnostics; no new relevance metrics"
            ),
            "scope_counts": {scope: len(values) for scope, values in orders.items()},
            "snapshot_sha256": snapshot_hash,
            "chosen_system": chosen,
            "examples": examples,
        },
        compressed=True,
    )
    print(
        f"Recorded {len(examples)} examples; scope counts: "
        f"{ {scope: len(values) for scope, values in orders.items()} }"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--model-dir", type=Path, default=ROOT.parents[1] / ".semantic-model")
    args = parser.parse_args()
    run(args.output, args.cache, args.model_dir)
