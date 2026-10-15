"""Offline development comparisons and blinded pooling on frozen food evidence.

No provider inference, data acquisition, eligibility override or database writes.
Held-out input requires a previously frozen selection file. Generated pools and
embeddings remain local; AI source judgments are separate from human relevance.
"""

import argparse
import gc
import gzip
import hashlib
import json
import re
import time
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

import numpy as np

from app.schemas.constraints import MealSearchConstraints
from app.services.recommendations import recommend_from_candidates
from research.phase1.snapshot import candidates, load
from research.phase2.verify import memory
from research.semantic_upgrade.legacy import fingerprint, query_status, recipe_text
from research.semantic_upgrade.models import ResearchEncoder
from research.semantic_upgrade.ranking import bm25, fuse, ordered, reranked
from research.semantic_upgrade.selection import configuration_hashes, validate_selection

ROOT = Path(__file__).parent


def write(path: Path, value, *, compressed=False):
    raw = (json.dumps(value, sort_keys=True, ensure_ascii=False, indent=2) + "\n").encode()
    path.write_bytes(gzip.compress(raw, mtime=0) if compressed else raw)


def evidence_views(recipe) -> dict[str, str]:
    """Grounded metadata plus source ingredients/actions; no query-driven labels."""
    method = re.split(
        r"(?m)^\s*(?:Adapted from Wikibooks contributors:|Source:|Source publication:|License:)",
        recipe.instructions,
        maxsplit=1,
    )[0].strip()
    data = recipe.import_record.data if recipe.import_record else {}
    metadata = data.get("semantic_metadata", {})
    native_title = metadata.get("native_title", "")
    cuisines = metadata.get("cuisines", [])
    names = sorted({line.ingredient.normalized_name for line in recipe.ingredients})
    overview = f"{recipe.name}. "
    if native_title:
        overview += f"Source title: {native_title}. "
    if cuisines:
        overview += f"Cuisine: {', '.join(cuisines)}. "
    overview += f"Ingredients: {', '.join(names)}."
    # Finishing directions often carry serving-temperature/texture information
    # that a long concatenated method loses after tokenizer truncation. Reordering
    # is for encoding only; the customer/source method remains untouched.
    ending = method[-600:]
    return {
        "v1": recipe_text(recipe),
        "overview": overview,
        "method": f"{recipe.name}. Finishing: {ending}. Preparation: {method[:1800]}",
        "v2": f"{overview} Finishing: {ending}. Preparation: {method[:1800]}",
        "lexical": f"{overview} {method}",
    }


def eligible_orders(recipes, scopes: set[str]) -> dict[str, list[int]]:
    result = {}
    for scope in sorted(scopes):
        ids, offset = [], 0
        while True:
            response = recommend_from_candidates(
                recipes,
                MealSearchConstraints(budget=None, recipe_scope=scope, offset=offset, limit=100),
            )
            ids.extend(recipe.id for recipe in response.recommendations)
            if len(ids) == response.total_feasible:
                break
            offset += 100
        if len(ids) != len(set(ids)):
            raise ValueError("Phase 1 pagination contains duplicate IDs")
        result[scope] = ids
    return result


def encodings(encoder, cache: dict, model: str, texts: list[str], *, query=False):
    signature = hashlib.sha256(
        json.dumps(encoder.manifest, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    rows = []
    for text in texts:
        key = (
            model
            + ":"
            + signature
            + (":query:" if query else ":document:")
            + hashlib.sha256(text.encode()).hexdigest()
        )
        if key not in cache:
            # Single-document encoding keeps int8 activation batch composition
            # stable across catalog sizes and permits exact content-hash reuse.
            vector = encoder.encode([text], query=query)[0]
            cache[key] = vector.tolist()
        rows.append(cache[key])
    matrix = np.asarray(rows, dtype=np.float32)
    if matrix.shape != (len(texts), 384) or not np.isfinite(matrix).all():
        raise ValueError("Invalid research embedding matrix")
    return matrix


def baseline_matrix(ids, views, index, encoder, cache):
    """Retain exact released vectors; encode added recipes with the pinned baseline."""
    missing = [rid for rid in ids if fingerprint(views[rid]["v1"]) not in index]
    added = (
        encodings(encoder, cache, "minilm-v1-pinned", [views[rid]["v1"] for rid in missing])
        if missing
        else []
    )
    added = dict(zip(missing, added, strict=True))
    rows = [
        index[fingerprint(views[rid]["v1"])]
        if fingerprint(views[rid]["v1"]) in index
        else added[rid]
        for rid in ids
    ]
    matrix = np.asarray(rows, dtype=np.float32)
    if matrix.shape != (len(ids), 384) or not np.isfinite(matrix).all():
        raise ValueError("Invalid frozen baseline vectors")
    return matrix


def run(snapshot: Path, model_root: Path, output: Path, *, split="development", selection=None):
    data, snapshot_hash = load(snapshot)
    if split == "held_out":
        validate_selection(selection, snapshot_hash, model_root)
    queries_path = ROOT / ("queries-" + split.replace("_", "-") + ".json")
    queries_raw = queries_path.read_text(encoding="utf-8").encode()
    query_manifest = json.loads((ROOT / "query-manifest.json").read_text(encoding="utf-8"))
    if hashlib.sha256(queries_raw).hexdigest() != query_manifest["splits"][split]["sha256"]:
        raise ValueError("Frozen query split changed")
    groups = json.loads(queries_raw)["groups"]
    queries = [
        {**query, "group": group["id"], "kind": group["kind"], "scope": group["recipe_scope"]}
        for group in groups
        for query in group["queries"]
    ]
    output.mkdir(parents=True, exist_ok=True)
    cache_path = output / "encodings.json.gz"
    cache = json.loads(gzip.decompress(cache_path.read_bytes())) if cache_path.exists() else {}
    recipes = candidates(data)
    capture = datetime.fromisoformat(data["captured_at"])

    class Frozen(datetime):
        @classmethod
        def now(cls, tz=None):
            return capture.astimezone(tz) if tz else capture.replace(tzinfo=None)

    with patch("app.services.recommendations.datetime", Frozen):
        orders = eligible_orders(recipes, {query["scope"] for query in queries})
    by_id = {recipe.id: recipe for recipe in recipes}
    ids = sorted({rid for values in orders.values() for rid in values})
    positions = {rid: position for position, rid in enumerate(ids)}
    views = {rid: evidence_views(by_id[rid]) for rid in ids}
    serving_index = json.loads(gzip.decompress((ROOT / "legacy_vectors.json.gz").read_bytes()))[
        "vectors"
    ]
    mini = ResearchEncoder(model_root / "minilm_v1")
    started = time.perf_counter()
    baseline = baseline_matrix(ids, views, serving_index, mini, cache)
    overview = encodings(mini, cache, "minilm-overview-v2", [views[rid]["overview"] for rid in ids])
    method = encodings(mini, cache, "minilm-method-v2", [views[rid]["method"] for rid in ids])
    mini_single = encodings(mini, cache, "minilm-evidence-v2", [views[rid]["v2"] for rid in ids])
    mini_queries = encodings(
        mini, cache, "minilm-query", [query["text"] for query in queries], query=True
    )
    timings = {"minilm_index_and_queries_ms": (time.perf_counter() - started) * 1000}
    write(cache_path, cache, compressed=True)
    del mini
    gc.collect()
    e5 = ResearchEncoder(model_root / "multilingual_e5")
    started = time.perf_counter()
    e5_documents = encodings(e5, cache, "e5-evidence-v2", [views[rid]["v2"] for rid in ids])
    e5_v1 = encodings(e5, cache, "e5-evidence-v1", [views[rid]["v1"] for rid in ids])
    e5_queries = encodings(e5, cache, "e5-query", [query["text"] for query in queries], query=True)
    timings["e5_index_and_queries_ms"] = (time.perf_counter() - started) * 1000
    timings["e5_process_memory"] = memory()
    write(cache_path, cache, compressed=True)
    del e5
    gc.collect()
    before_bge = memory()
    bge = ResearchEncoder(model_root / "bge_small_en")
    bge_timings = {"session_load_ms": bge.load_ms, "memory_before_model": before_bge}
    for view in ("v1", "v2"):
        started, cached_before = time.perf_counter(), len(cache)
        matrix = encodings(bge, cache, "bge-evidence-" + view, [views[rid][view] for rid in ids])
        bge_timings[view + "_index_ms"] = (time.perf_counter() - started) * 1000
        bge_timings[view + "_new_encodings"] = len(cache) - cached_before
        if view == "v1":
            bge_v1 = matrix
        else:
            bge_documents = matrix
    started, cached_before = time.perf_counter(), len(cache)
    bge_queries = encodings(
        bge, cache, "bge-query", [query["text"] for query in queries], query=True
    )
    bge_timings["queries_ms"] = (time.perf_counter() - started) * 1000
    bge_timings["query_new_encodings"] = len(cache) - cached_before
    bge_timings["memory_after_model_and_index"] = memory()
    bge_timings["vector_index_bytes_per_view"] = int(bge_documents.nbytes)
    timings["bge"] = bge_timings
    write(cache_path, cache, compressed=True)
    del bge
    gc.collect()
    cross = ResearchEncoder(model_root / "cross_encoder")
    results, pools = [], {}
    for query_index, query in enumerate(queries):
        eligible = orders[query["scope"]]
        rows = [positions[rid] for rid in eligible]
        vector = mini_queries[query_index]
        mini_scores = dict(zip(eligible, baseline[rows] @ vector, strict=True))
        overview_scores = overview[rows] @ vector
        method_scores = method[rows] @ vector
        multi_scores = dict(zip(eligible, (overview_scores + method_scores) / 2, strict=True))
        single_scores = dict(zip(eligible, mini_single[rows] @ vector, strict=True))
        e5_scores = dict(zip(eligible, e5_documents[rows] @ e5_queries[query_index], strict=True))
        e5_v1_scores = dict(zip(eligible, e5_v1[rows] @ e5_queries[query_index], strict=True))
        bge_scores = dict(
            zip(eligible, bge_documents[rows] @ bge_queries[query_index], strict=True)
        )
        bge_v1_scores = dict(zip(eligible, bge_v1[rows] @ bge_queries[query_index], strict=True))
        lexical = bm25(query["text"], {rid: views[rid]["lexical"] for rid in eligible})
        lexical_order = ordered(eligible, lexical)
        positive_lexical = [rid for rid in lexical_order if lexical[rid] > 0]
        mini_order = ordered(eligible, mini_scores)
        e5_order = ordered(eligible, e5_scores)
        bge_order = ordered(eligible, bge_scores)
        multi_order = ordered(eligible, multi_scores)
        current_status = query_status(query["text"])
        current_status = current_status or (
            "weak_match" if max(mini_scores.values(), default=0) < 0.22 else "semantic"
        )
        rankings = {
            "minilm_current": mini_order if current_status == "semantic" else eligible,
            "minilm_v1_raw": mini_order,
            "minilm_multiview": multi_order,
            "minilm_evidence_v2": ordered(eligible, single_scores),
            "bm25": lexical_order,
            "minilm_rrf": fuse(eligible, multi_order, positive_lexical),
            "e5_dense": e5_order,
            "e5_evidence_v1": ordered(eligible, e5_v1_scores),
            "e5_rrf": fuse(eligible, e5_order, positive_lexical),
            "bge_evidence_v1": ordered(eligible, bge_v1_scores),
            "bge_dense": bge_order,
            "bge_rrf": fuse(eligible, bge_order, positive_lexical),
        }
        rerank_times = {}
        for system in ("minilm_rrf", "e5_rrf"):
            initial = rankings[system]
            head = initial[:20]
            started = time.perf_counter()
            logits = cross.rerank(query["text"], [views[rid]["v2"] for rid in head])
            rerank_times[system] = (time.perf_counter() - started) * 1000
            scores = dict(zip(head, logits, strict=True))
            rankings[system + "_cross20"] = reranked(eligible, initial, ordered(head, scores))
        pool = pools.setdefault(query["group"], set())
        for ranking in rankings.values():
            if len(ranking) != len(eligible) or set(ranking) != set(eligible):
                raise ValueError("Experimental ranking changed eligibility")
            pool.update(ranking[:10])
        results.append(
            {
                **query,
                "eligible": len(eligible),
                "current_status": current_status,
                "rankings": rankings,
                "cross_encoder_ms": rerank_times,
            }
        )
    report = {
        "split": split,
        "evidence_time": data["captured_at"],
        "configuration_hashes": configuration_hashes(model_root),
        "snapshot_sha256": snapshot_hash,
        "queries_sha256": hashlib.sha256(
            queries_path.read_text(encoding="utf-8").encode()
        ).hexdigest(),
        "selection_sha256": hashlib.sha256(selection.read_bytes()).hexdigest()
        if selection
        else None,
        "label_status": "Unjudged; rankings are not evidence of relevance improvement",
        "systems": list(results[0]["rankings"]),
        "scope_counts": {scope: len(values) for scope, values in orders.items()},
        "timings": timings,
        "results": results,
    }
    write(output / f"{split}-rankings.json.gz", report, compressed=True)
    blinded = []
    for group in groups:
        for rid in sorted(
            pools[group["id"]],
            key=lambda key: hashlib.sha256(f"{group['id']}:{key}".encode()).hexdigest(),
        ):
            recipe = by_id[rid]
            blinded.append(
                {
                    "group": group["id"],
                    "queries": group["queries"],
                    "recipe_id": rid,
                    "name": recipe.name,
                    "source_url": recipe.import_record.source_url if recipe.import_record else None,
                    "evidence": views[rid]["lexical"],
                    "grade_0_to_3": None,
                    "assessor": None,
                    "evidence_spans": [],
                }
            )
    write(output / f"{split}-blinded-pool.json.gz", blinded, compressed=True)
    summary = {key: value for key, value in report.items() if key != "results"}
    summary.update({"queries": len(queries), "groups": len(groups), "pooled_pairs": len(blinded)})
    write(output / f"{split}-run-summary.json", summary)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", required=True, type=Path)
    parser.add_argument("--model-root", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--split", choices=["development", "held_out"], default="development")
    parser.add_argument("--selection", type=Path)
    arguments = parser.parse_args()
    run(
        arguments.snapshot,
        arguments.model_root,
        arguments.output,
        split=arguments.split,
        selection=arguments.selection,
    )
