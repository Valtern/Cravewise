"""Expanded-catalog source-property diagnostics using the unchanged Phase 2 queries."""

import gzip
import hashlib
import json
from pathlib import Path

import numpy as np

from app.schemas.constraints import MealSearchConstraints
from app.services.recommendations import recommend_from_candidates
from app.services.semantic import fingerprint, lexical_score, recipe_text
from research.phase1.snapshot import candidates, load
from research.phase2.run import judgment, metrics

ROOT = Path(__file__).parent
PHASE2 = ROOT.parent / "phase2"


def run() -> dict:
    data, snapshot_hash = load(ROOT / "catalog_expanded.json.gz")
    recipes = candidates(data)
    queries_raw = (PHASE2 / "queries.json").read_text("utf-8")
    queries = json.loads(queries_raw)
    query_vectors = json.loads(gzip.decompress((PHASE2 / "encodings.json.gz").read_bytes()))[
        "queries"
    ]
    # Historical diagnostics bind the original index, not later serving additions.
    index_path = ROOT.parent / "semantic_upgrade/legacy_vectors.json.gz"
    index = json.loads(gzip.decompress(index_path.read_bytes()))["vectors"]
    names = {r["ingredient"]["id"]: r["ingredient"]["normalized_name"] for r in data["ingredients"]}
    rows = {
        r["recipe"]["id"]: {
            **r,
            # Published credits are not cooking evidence for property predicates.
            "recipe": {
                **r["recipe"],
                "instructions": r["recipe"]["instructions"].split("\n\nSource:")[0],
            },
            "ingredient_names": [names[line["ingredient_id"]] for line in r["lines"]],
        }
        for r in data["recipes"]
    }
    texts = {r.id: recipe_text(r) for r in recipes}
    scopes = {}
    for scope in sorted({q["scope"] for q in queries}):
        ids = []
        offset = 0
        while True:
            response = recommend_from_candidates(
                recipes,
                MealSearchConstraints(budget=None, recipe_scope=scope, offset=offset, limit=100),
            )
            ids.extend(r.id for r in response.recommendations)
            if len(ids) == response.total_feasible:
                break
            offset += 100
        assert len(ids) == len(set(ids))
        scopes[scope] = ids
    results = []
    for q in queries:
        ids = scopes[q["scope"]]
        grades = {rid: judgment(rows[rid], q)[0] for rid in ids}
        matrix = np.array([index[fingerprint(texts[rid])] for rid in ids], dtype=np.float32)
        vector = np.array(query_vectors[q["id"]], dtype=np.float32)
        dense = dict(zip(ids, np.einsum("ij,j->i", matrix, vector), strict=True))
        lexical = {rid: lexical_score(q["query"], texts[rid]) for rid in ids}
        for system, ranking in {
            "phase1": ids,
            "lexical": sorted(ids, key=lambda rid: -lexical[rid]),
            "dense": sorted(ids, key=lambda rid: -round(float(dense[rid]), 6)),
        }.items():
            results.append(
                {
                    "query_id": q["id"],
                    "split": q["split"],
                    "system": system,
                    "eligible": len(ids),
                    **metrics(ranking, grades),
                    "top5": [
                        {"id": rid, "name": rows[rid]["recipe"]["name"], "grade": grades[rid]}
                        for rid in ranking[:5]
                    ],
                }
            )
    return {
        "snapshot_sha256": snapshot_hash,
        "queries_sha256": hashlib.sha256(queries_raw.encode()).hexdigest(),
        "index_sha256": hashlib.sha256(index_path.read_bytes()).hexdigest(),
        "label_kind": "Reused source-property diagnostics; no new held-out or human validation",
        "scope_counts": {scope: len(ids) for scope, ids in scopes.items()},
        "summary": {
            split: {
                system: {
                    metric: round(
                        float(
                            np.mean(
                                [
                                    r[metric]
                                    for r in results
                                    if r["system"] == system
                                    and (split == "all" or r["split"] == split)
                                ]
                            )
                        ),
                        6,
                    )
                    for metric in ("ndcg5", "precision5", "mrr")
                }
                for system in ("phase1", "lexical", "dense")
            }
            for split in ("development", "held_out", "all")
        },
        "per_query": results,
    }


if __name__ == "__main__":
    report = run()
    (ROOT / "ranking.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report["summary"], indent=2))
