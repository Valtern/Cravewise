"""Reproduce source-property diagnostics; these are not independent human judgments."""

import argparse
import csv
import gzip
import hashlib
import json
import math
import re
from pathlib import Path

import numpy as np

from app.schemas.constraints import MealSearchConstraints
from app.services.recommendations import recommend_from_candidates
from app.services.semantic import Encoder, fingerprint, lexical_score, recipe_text
from research.phase1.snapshot import candidates, load

ROOT = Path(__file__).parent


def judgment(row, spec):
    """Independent plain-snapshot property predicates; never call retrieval/token helpers."""
    values = {
        "name": row["recipe"]["name"],
        "method": row["recipe"]["instructions"].split("\n\nAdapted from")[0],
        "ingredient": " ".join(row["ingredient_names"]),
    }
    checks = []
    evidence = []
    for clause in spec["criteria"]:
        key, pattern = next(iter(clause.items()))
        if key == "minutes_lte":
            minutes = row["recipe"]["prep_minutes"]
            passed = minutes is not None and 0 < minutes <= pattern
            quote = str(minutes)
        else:
            match = re.search(pattern, values[key], re.I)
            passed, quote = bool(match), match.group() if match else ""
        checks.append(passed)
        evidence.append({"field": key, "matched": passed, "evidence": quote})
    return (2 if all(checks) else 1 if any(checks) else 0), evidence


def metrics(ids, grades, k=5):
    gains = [grades[i] for i in ids[:k]]
    dcg = sum((2**grade - 1) / math.log2(pos + 2) for pos, grade in enumerate(gains))
    ideal = sum(
        (2**grade - 1) / math.log2(pos + 2)
        for pos, grade in enumerate(sorted(grades.values(), reverse=True)[:k])
    )
    # Precision uses full-property matches; partial matches count only for nDCG.
    return {
        # Stable artifact precision across Windows/Python 3.11 and Linux/3.12.
        "ndcg5": round(dcg / ideal, 12) if ideal else 0,
        "precision5": sum(g == 2 for g in gains) / k,
        "mrr": next((1 / (pos + 1) for pos, i in enumerate(ids) if grades[i] == 2), 0),
    }


def run(encode=False):
    data, snapshot_hash = load(ROOT / "catalog.json.gz")
    recipes = candidates(data)
    query_text = (ROOT / "queries.json").read_text(encoding="utf-8")
    queries = json.loads(query_text)
    ingredient_names = {
        r["ingredient"]["id"]: r["ingredient"]["normalized_name"] for r in data["ingredients"]
    }
    rows = {
        r["recipe"]["id"]: {
            **r,
            "ingredient_names": [ingredient_names[line["ingredient_id"]] for line in r["lines"]],
        }
        for r in data["recipes"]
    }
    texts = {r.id: recipe_text(r) for r in recipes}
    if encode:
        encoder = Encoder(Path(".semantic-model"))
        vectors = {
            "queries": {q["id"]: encoder.encode([q["query"]])[0].tolist() for q in queries},
            "titles": {str(r.id): encoder.encode([r.name])[0].tolist() for r in recipes},
        }
        (ROOT / "encodings.json.gz").write_bytes(
            gzip.compress(json.dumps(vectors, sort_keys=True).encode(), mtime=0)
        )
    vectors = json.loads(gzip.decompress((ROOT / "encodings.json.gz").read_bytes()))
    # Catalog growth must not change the frozen diagnostic experiment's inputs.
    index = json.loads(gzip.decompress((ROOT / "recipe_vectors.json.gz").read_bytes()))["vectors"]
    systems = {
        "phase1": None,
        "lexical": None,
        "dense": 0,
        "hybrid015": 0.15,
        "hybrid030": 0.30,
        "rrf60": None,
        "title_dense": None,
    }
    results, judgments, review_pool = [], [], []
    for q in queries:
        baseline = recommend_from_candidates(
            recipes, MealSearchConstraints(budget=None, recipe_scope=q["scope"], limit=100)
        )
        ids = [r.id for r in baseline.recommendations]
        assert len(ids) == baseline.total_feasible  # all judged scopes fit a page
        grades = {}
        for rid in ids:
            grade, evidence = judgment(rows[rid], q)
            grades[rid] = grade
            judgments.append(
                {"query_id": q["id"], "recipe_id": rid, "grade": grade, "evidence": evidence}
            )
        query = np.array(vectors["queries"][q["id"]], dtype=np.float32)
        dense = {rid: float(np.dot(query, index[fingerprint(texts[rid])])) for rid in ids}
        lexical = {rid: lexical_score(q["query"], texts[rid]) for rid in ids}
        title = {rid: float(np.dot(query, vectors["titles"][str(rid)])) for rid in ids}
        dranks = {rid: pos for pos, rid in enumerate(sorted(ids, key=lambda i: -dense[i]), 1)}
        lranks = {rid: pos for pos, rid in enumerate(sorted(ids, key=lambda i: -lexical[i]), 1)}
        rankings = {}
        for system, weight in systems.items():
            if system == "phase1":
                ranking = ids
            elif system == "lexical":
                ranking = sorted(ids, key=lambda i: -lexical[i])
            elif system == "title_dense":
                ranking = sorted(ids, key=lambda i: -title[i])
            elif system == "rrf60":
                ranking = sorted(ids, key=lambda i: -(1 / (60 + dranks[i]) + 1 / (60 + lranks[i])))
            else:
                ranking = sorted(ids, key=lambda i: -round(dense[i] + weight * lexical[i], 6))
            rankings[system] = ranking
            results.append(
                {
                    "query_id": q["id"],
                    "split": q["split"],
                    "system": system,
                    **metrics(ranking, grades),
                    "top5": [
                        {"id": i, "name": rows[i]["recipe"]["name"], "grade": grades[i]}
                        for i in ranking[:5]
                    ],
                }
            )
        # Blinded candidates sorted by a fixed hash, no system identity or labels.
        pool = set(i for ranking in rankings.values() for i in ranking[:5])
        for rid in sorted(
            pool, key=lambda i: hashlib.sha256(f"{q['id']}:{i}".encode()).hexdigest()
        ):
            review_pool.append(
                {
                    "query_id": q["id"],
                    "query": q["query"],
                    "recipe_id": rid,
                    "name": rows[rid]["recipe"]["name"],
                    "source_url": rows[rid]["import"]["source_url"],
                    "attribution": rows[rid]["recipe"]["instructions"],
                    "evidence": texts[rid],
                    "human_grade_0_to_2": "",
                    "reviewer": "",
                }
            )
    summary = {}
    for split in ["development", "held_out", "all"]:
        summary[split] = {
            system: {
                metric: round(
                    float(
                        np.mean(
                            [
                                row[metric]
                                for row in results
                                if row["system"] == system
                                and (split == "all" or row["split"] == split)
                            ]
                        )
                    ),
                    6,
                )
                for metric in ["ndcg5", "precision5", "mrr"]
            }
            for system in systems
        }
    report = {
        "snapshot_sha256": snapshot_hash,
        "queries_sha256": hashlib.sha256(query_text.encode("utf-8")).hexdigest(),
        "label_kind": "source-property diagnostics; no independent human judgments",
        "summary": summary,
        "per_query": results,
    }
    (ROOT / "results.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    (ROOT / "judgments.json").write_text(
        json.dumps(judgments, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    with (ROOT / "human_review.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(review_pool[0]))
        writer.writeheader()
        writer.writerows(review_pool)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--encode", action="store_true")
    args = parser.parse_args()
    run(args.encode)
