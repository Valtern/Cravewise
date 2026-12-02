"""Compare catalog vector geometry and time the complete hybrid ranking operation."""

import argparse
import json
import time
from collections import Counter
from pathlib import Path

import numpy as np

from app.services import culinary_hybrid, semantic
from app.services.query_router import serving_query_status
from research.culinary_cards import compiler
from research.culinary_cards.run_ablation import read, sha, validate_order, write
from research.phase1.snapshot import candidates, load


def geometry(matrix, recipes):
    norms = np.linalg.norm(matrix, axis=1)
    if len(recipes) < 2 or not np.allclose(norms, 1, atol=1e-4):
        raise ValueError("Expected two or more unit-normalized vectors")
    matrix = matrix / norms[:, None]
    # Bounded blocks also work for larger catalog releases.
    cosine_sum, hubs = 0.0, Counter()
    for start in range(0, len(matrix), 128):
        scores = matrix[start : start + 128] @ matrix.T
        rows = np.arange(len(scores))
        scores[rows, start + rows] = 0
        cosine_sum += scores.sum(dtype=np.float64)
        scores[rows, start + rows] = -np.inf
        hubs.update(scores.argmax(axis=1).tolist())
    return {
        "mean_pairwise_cosine": cosine_sum / (len(matrix) * (len(matrix) - 1)),
        "distinct_nearest_neighbors": len(hubs),
        "max_top1_occurrences": max(hubs.values()),
        "top1_hubs": [
            {"recipe_id": recipes[i].id, "name": recipes[i].name, "occurrences": count}
            for i, count in hubs.most_common(5)
        ],
    }


def run(args):
    snapshot, snapshot_hash = load(args.snapshot)
    baseline = read(args.baseline)
    if baseline["provenance"]["snapshot_sha256_uncompressed"] != snapshot_hash:
        raise ValueError("Different baseline catalog")
    recipes = candidates(snapshot)
    by_id = {r.id: r for r in recipes}
    ordinary = read(args.ordinary_index)["vectors"]
    cards = read(args.cards)["cards"]
    sources = compiler.catalog_sources(snapshot)
    if len(cards) != len(recipes) or any(
        c["source_sha256"] != compiler.digest(s) for c, s in zip(cards, sources, strict=True)
    ):
        raise ValueError("Changed card or source evidence")
    raw = np.asarray([ordinary[semantic.fingerprint(semantic.recipe_text(r))] for r in recipes])
    minilm = semantic.Encoder(args.minilm)
    compact = np.concatenate(
        [minilm.encode([c["abstract"] for c in cards[i : i + 8]]) for i in range(0, len(cards), 8)]
    )
    start = time.perf_counter()
    hybrid = culinary_hybrid.HybridEngine(
        args.hybrid_model, args.hybrid_index, sha(args.hybrid_index)
    )
    load_seconds = time.perf_counter() - start
    index_rows = [hybrid.records[culinary_hybrid.recipe_key(r)]["index"] for r in recipes]
    # No padding or truncation is active on this independent tokenizer.
    from tokenizers import Tokenizer

    tokenizer = Tokenizer.from_file(str(args.hybrid_model / "tokenizer.json"))
    tokenizer.no_truncation()
    tokenizer.no_padding()
    lengths = []
    for r, c in zip(recipes, cards, strict=True):
        names = [r.name, *c["aliases"]]
        passage = f"passage: {'. '.join(names)}. {c['abstract']}"
        lengths.append(len(tokenizer.encode(passage).ids))
    timings = []
    for row in baseline["results"]:
        if not row["eligible"] or serving_query_status(row["text"], multilingual=True):
            continue
        eligible = [by_id[i] for i in row["eligible"]]
        start = time.perf_counter()
        ranking, evidence, _ = hybrid.rank(row["text"], eligible)
        duration_ms = (time.perf_counter() - start) * 1000
        validate_order(row["eligible"], ranking)
        if set(evidence) != set(ranking):
            raise ValueError("Missing ranking evidence")
        timings.append(duration_ms)
    return {
        "snapshot_sha256": snapshot_hash,
        "cards_sha256": sha(args.cards),
        "hybrid_index_sha256": sha(args.hybrid_index),
        "recipes": len(recipes),
        "geometry": {
            "raw_minilm": geometry(raw, recipes),
            "compiled_minilm": geometry(compact, recipes),
            "compiled_multilingual_e5": geometry(hybrid.vectors[index_rows], recipes),
        },
        "hybrid_passage_tokens": {
            "limit": culinary_hybrid.MAX_PASSAGE_TOKENS,
            "max": max(lengths),
            "would_truncate": sum(n > culinary_hybrid.MAX_PASSAGE_TOKENS for n in lengths),
        },
        "full_rank_cpu": {
            "scope": (
                "Local sequential CPU over all eligible recipes. Includes freshness checks. "
                "Timing starts after Phase 1 and excludes HTTP."
            ),
            "model_and_index_load_seconds": load_seconds,
            "requests": len(timings),
            "first_ms": timings[0],
            "warm_p50_ms": np.percentile(timings[1:], 50),
            "warm_p95_ms": np.percentile(timings[1:], 95),
        },
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for field in (
        "snapshot",
        "baseline",
        "ordinary-index",
        "cards",
        "hybrid-index",
        "hybrid-model",
        "output",
    ):
        parser.add_argument("--" + field, required=True, type=Path)
    parser.add_argument("--minilm", type=Path, default=compiler.BACKEND / ".semantic-model")
    args = parser.parse_args()
    report = run(args)
    write(args.output, report)
    print(json.dumps(report, indent=2))
