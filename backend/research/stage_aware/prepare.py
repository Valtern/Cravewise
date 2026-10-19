"""Export frozen public food evidence and synthetic research queries for Colab.

No credentials, customers, database connections or held-out query access.
"""

import argparse
import hashlib
import json
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

import numpy as np

from app.services.craving_reranker import recipe_evidence
from app.services.semantic import Encoder, fingerprint, query_status, recipe_text
from research.phase1.snapshot import candidates, load
from research.semantic_upgrade.experiment import eligible_orders, write
from research.semantic_upgrade.metrics import read

ROOT = Path(__file__).parent
BACKEND = ROOT.parents[1]
PRIOR = ROOT.parent / "semantic_upgrade"
SNAPSHOT = ROOT.parent / "asian_catalog/catalog_expanded.json.gz"
ACCEPTANCE = [
    "I want pineapple pizza but make it less cheesy",
    "crispy chicken with creamy sauce",
    "spicy tomato soup but not too sour",
    "Find fish tacos; use flaky spiced fish; keep the tortillas warm; add crisp cabbage slaw",
    "Find a chicken salad; use crisp fresh greens; add tender cooked chicken; keep it light",
    "Find a warm beef stew; include soft vegetables; "
    "make the beef fork tender; use thick savory gravy",
    "Find a mushroom risotto; make the rice creamy; keep the mushrooms tender; add savory cheese",
]


def prepare(output, *, query_path=PRIOR / "queries-development.json", include_acceptance=True):
    snapshot, sha = load(SNAPSHOT)
    recipes = candidates(snapshot)
    by_id = {recipe.id: recipe for recipe in recipes}
    capture = datetime.fromisoformat(snapshot["captured_at"])

    class Frozen(datetime):
        @classmethod
        def now(cls, tz=None):
            return capture.astimezone(tz) if tz else capture.replace(tzinfo=None)

    with patch("app.services.recommendations.datetime", Frozen):
        orders = eligible_orders(recipes, {"all", "meals"})
    queries = [
        {**query, "group": group["id"], "kind": group["kind"], "scope": group["recipe_scope"]}
        for group in read(query_path)["groups"]
        for query in group["queries"]
    ]
    queries += [
        {
            "id": f"acceptance-{i}",
            "group": f"acceptance-{i}",
            "kind": "acceptance",
            "scope": "meals",
            "language": "en",
            "text": query,
        }
        for i, query in enumerate(ACCEPTANCE if include_acceptance else [], 1)
    ]
    ids = sorted(orders["all"])
    position = {rid: i for i, rid in enumerate(ids)}
    texts = {rid: recipe_text(by_id[rid]) for rid in ids}
    index = read(BACKEND / "app/data/semantic_vectors.json.gz")["vectors"]
    matrix = np.asarray([index[fingerprint(texts[rid])] for rid in ids], dtype=np.float32)
    encoder = Encoder(BACKEND / ".semantic-model")
    results = []
    for query in queries:
        vector = encoder.encode([query["text"]])[0]
        scores = matrix @ vector
        order = sorted(
            orders[query["scope"]], key=lambda rid: -round(float(scores[position[rid]]), 6)
        )
        results.append({**query, "baseline": order, "serving_guard": query_status(query["text"])})
    source = BACKEND / "app/services/craving_reranker.py"
    payload = {
        "snapshot_sha256": sha,
        "query_file_sha256": hashlib.sha256(query_path.read_bytes()).hexdigest(),
        "reranker_source_sha256": hashlib.sha256(source.read_text().encode()).hexdigest(),
        "scope_counts": {scope: len(order) for scope, order in orders.items()},
        "documents": {
            str(rid): {
                "name": by_id[rid].name,
                "text": recipe_evidence(by_id[rid]),
                "source_url": by_id[rid].import_record.source_url,
            }
            for rid in ids
        },
        "queries": results,
        "evidence_class": (
            "Development synthetic cravings and public food evidence; no human labels"
        ),
    }
    write(output, payload, compressed=output.suffix == ".gz")
    print(
        json.dumps(
            {
                "queries": len(results),
                "scopes": payload["scope_counts"],
                "bytes": output.stat().st_size,
            }
        )
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--query-file", type=Path, default=PRIOR / "queries-development.json")
    parser.add_argument("--no-acceptance", action="store_true")
    args = parser.parse_args()
    prepare(args.output, query_path=args.query_file, include_acceptance=not args.no_acceptance)
