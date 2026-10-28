"""Consumed-label diagnostics of the actual serving ranker; no training or new judgments."""

import argparse
import hashlib
import json
import statistics
import time
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

from app.schemas.constraints import MealSearchConstraints
from app.services import semantic, source_aware
from app.services.recommendations import recommend_from_candidates
from app.services.source_evidence import source_text
from research.cpu_distillation.data import read, write
from research.known_item.dataset import frozen_catalog
from research.phase2.verify import memory

ROOT = Path(__file__).parent


def bounds(order, labels):
    grades = {int(r): max(range(4), key=lambda i: p[i]) for r, p in labels.items()}
    top = order[:5]
    unjudged = sum(r not in grades for r in top)
    useful = sum(grades.get(r, 4) <= 1 for r in top)
    complete = sum(grades.get(r, 4) == 0 for r in top)
    return {
        "useful_p5_lower": useful / 5,
        "useful_p5_upper": (useful + unjudged) / 5,
        "complete_p5_lower": complete / 5,
        "complete_p5_upper": (complete + unjudged) / 5,
        "useful_request_lower": int(useful > 0),
        "useful_request_upper": int(useful + unjudged > 0),
        "complete_request_lower": int(complete > 0),
        "complete_request_upper": int(complete + unjudged > 0),
        "unjudged_top5": unjudged,
    }


def run(model_directory, output):
    snapshot, sha, recipes, eligible = frozen_catalog()
    payload = read(ROOT.parent / "cpu_distillation/input.json.gz")
    previous = read(ROOT.parent / "cpu_distillation/evaluation.json.gz")["results"]
    capture = datetime.fromisoformat(snapshot["captured_at"])

    class Frozen(datetime):
        @classmethod
        def now(cls, tz=None):
            return capture.astimezone(tz) if tz else capture.replace(tzinfo=None)

    base = []
    with patch("app.services.recommendations.datetime", Frozen):
        for offset in range(0, len(eligible), 100):
            page = recommend_from_candidates(
                recipes.values(),
                MealSearchConstraints(budget=None, recipe_scope="all", limit=100, offset=offset),
            )
            base.extend(page.recommendations)
    assert [r.id for r in base] == eligible
    dense_docs = {r: semantic.recipe_text(recipes[r]) for r in eligible}
    source_docs = {r: source_text(recipes[r]) for r in eligible}
    before = memory()
    start = time.monotonic()
    engine = source_aware.SourceAwareEngine(model_directory)
    load_seconds = time.monotonic() - start
    after = memory()
    rows = []
    for query in payload["queries"]:
        if query["split"] != "test":
            continue
        start = time.monotonic()
        ordinary, status = semantic.rank_feasible(base, dense_docs, query["text"])
        baseline_seconds = time.monotonic() - start
        order = [r.id for r in ordinary]
        assert order == previous[query["id"]]["orders"]["baseline"], query["id"]
        error = None
        start = time.monotonic()
        try:
            new_order, _ = engine.rank(
                query["text"], order, source_docs, {r.id: r.craving.cosine for r in ordinary}
            )
        except Exception as exc:
            new_order, error = order, type(exc).__name__ + ": " + str(exc)
        elapsed = time.monotonic() - start
        assert len(new_order) == len(order) and set(new_order) == set(order)
        labels = previous[query["id"]]["teacher"]["labels"]
        grades = {int(r): max(range(4), key=lambda i: p[i]) for r, p in labels.items()}
        rows.append(
            {
                "id": query["id"],
                "text": query["text"],
                "group": query["group"],
                "status": status,
                "fallback": error,
                "ordinary_seconds": baseline_seconds,
                "experimental_seconds": elapsed,
                "orders": {"ordinary": order, "experimental": new_order},
                "top5_names": {
                    name: [recipes[r].name for r in ids[:5]]
                    for name, ids in [("ordinary", order), ("experimental", new_order)]
                },
                "metrics": {
                    "ordinary": bounds(order, labels),
                    "experimental": bounds(new_order, labels),
                },
                "observed_useful_top50": sum(grades.get(r, 4) <= 1 for r in order[:50]),
            }
        )
        print(
            json.dumps({"id": query["id"], "seconds": round(elapsed, 3), "fallback": error}),
            flush=True,
        )
    report = {
        "kind": "Consumed synthetic requests and Qwen grades; NOT human or held-out validation",
        "policy": source_aware.POLICY,
        "index_sha256": source_aware.INDEX_SHA256,
        "snapshot_sha256": sha,
        "eligible": len(eligible),
        "queries": len(rows),
        "model_load_seconds": load_seconds,
        "memory_before": before,
        "memory_after_load": after,
        "memory_after_all": memory(),
        "fallbacks": sum(r["fallback"] is not None for r in rows),
        "means": {
            mode: {
                key: statistics.mean(r["metrics"][mode][key] for r in rows)
                for key in rows[0]["metrics"][mode]
            }
            for mode in ["ordinary", "experimental"]
        },
        "latency": {
            mode: {
                "median": statistics.median(r[mode + "_seconds"] for r in rows),
                "max": max(r[mode + "_seconds"] for r in rows),
            }
            for mode in ["ordinary", "experimental"]
        },
        "input_sha256": hashlib.sha256(
            (ROOT.parent / "cpu_distillation/input.json.gz").read_bytes()
        ).hexdigest(),
        "rows": rows,
    }
    write(output, report)
    print(json.dumps({k: v for k, v in report.items() if k != "rows"}, indent=2))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--model-dir", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    run(args.model_dir, args.output)
