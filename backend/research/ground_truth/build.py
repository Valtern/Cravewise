"""Freeze candidate opportunity from public snapshot; never query a live database."""

import argparse
import hashlib
import json
import re
from collections import Counter
from pathlib import Path

import numpy as np

from app.services.craving_reranker import recipe_evidence
from app.services.semantic import (
    MODEL_REVISION,
    Encoder,
    fingerprint,
    load_vectors,
    query_status,
    recipe_text,
)
from research.craving_diagnosis.diagnose import read, write
from research.craving_diagnosis.scope import analyze as scope_summary
from research.known_item.dataset import frozen_catalog
from research.semantic_upgrade.ranking import bm25, ordered

ROOT = Path(__file__).resolve().parent
SEED = "ground-truth-pilot-20261028-v2"


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def freeze():
    from datetime import datetime
    from unittest.mock import patch

    from research.semantic_upgrade.experiment import eligible_orders

    cases = read(ROOT / "cases.json")["cases"]
    snapshot, sha, recipes, all_order = frozen_catalog()
    capture = datetime.fromisoformat(snapshot["captured_at"])

    class Frozen(datetime):
        @classmethod
        def now(cls, tz=None):
            return capture.astimezone(tz) if tz else capture.replace(tzinfo=None)

    with patch("app.services.recommendations.datetime", Frozen):
        orders = eligible_orders(list(recipes.values()), {c["scope"] for c in cases})
    assert orders["all"] == all_order
    encoder = Encoder(ROOT.parents[1] / ".semantic-model")
    index = load_vectors()
    documents, vectors = {}, {}
    for rid in all_order:
        recipe = recipes[rid]
        data = recipe.import_record.data
        text = recipe_text(recipe)
        key = fingerprint(text)
        vectors[rid] = index[key] if key in index else encoder.encode([text])[0].tolist()
        documents[str(rid)] = {
            "name": recipe.name,
            "source": data.get("source", "unknown"),
            "source_url": recipe.import_record.source_url,
            "source_content_hash": data.get("content_hash"),
            "evidence": recipe_evidence(recipe).split("\nPreparation:", 1)[0]
            + "\nPreparation: "
            + re.split(
                r"(?m)^\s*(?:Adapted from Wikibooks contributors:|Source:"
                r"|Source publication:|License:)",
                recipe.instructions,
                maxsplit=1,
            )[0].strip(),
            "attribution": data.get("attribution", ""),
            "source_notice": "\n".join(
                re.split(
                    r"(?m)(?=^\s*(?:Adapted from Wikibooks contributors:|Source:"
                    r"|Source publication:|License:))",
                    recipe.instructions,
                    maxsplit=1,
                )[1:]
            ),
            "rights_note": data.get("curation", {}).get(
                "rights_review_note", "See frozen source provenance"
            ),
        }
    queries = {}
    for case in cases:
        ids = orders[case["scope"]]
        query = case["text"]
        rows = np.asarray([vectors[rid] for rid in ids], dtype=np.float32)
        scores = np.einsum("ij,j->i", rows, encoder.encode([query])[0])
        dense = ordered(ids, dict(zip(ids, scores, strict=True)))
        fulltext = ordered(ids, bm25(query, {rid: documents[str(rid)]["evidence"] for rid in ids}))
        title = ordered(ids, bm25(query, {rid: documents[str(rid)]["name"] for rid in ids}))
        status = query_status(query)
        actual = ids if status else dense
        channels = {
            "dense10": dense[:10],
            "fulltext_bm25_10": fulltext[:10],
            "title_bm25_5": title[:5],
            "actual_display5": actual[:5],
        }
        pooled = set(r for group in channels.values() for r in group)
        tail = []
        publishers = sorted(
            {documents[str(r)]["source"] for r in ids},
            key=lambda s: digest(f"{SEED}:{case['id']}:{s}"),
        )
        for source in publishers:
            available = [
                r for r in ids if r not in pooled and documents[str(r)]["source"] == source
            ]
            if available:
                chosen = min(available, key=lambda r: digest(f"{SEED}:{case['id']}:{r}"))
                tail.append(chosen)
            if len(tail) == 6:
                break
        channels["source_tail6"] = tail
        if case["anchor_id"] is not None:
            if case["anchor_id"] not in ids:
                raise ValueError("Draft anchor is not Phase-1 eligible")
            channels["draft_anchor"] = [case["anchor_id"]]
        pooled.update(r for group in channels.values() for r in group)
        if case["exhaustive_review"]:
            channels["exhaustive"] = ids
            pooled = set(ids)
        queries[case["id"]] = {
            "eligible": ids,
            "pool": sorted(pooled),
            "channels": channels,
            "rankings": {"dense": dense, "fulltext_bm25": fulltext, "title_bm25": title},
            "baseline": {
                "shown": actual[:5],
                "action": "guidance" if status else "recommend",
                "claims_complete": [],
                "serving_guard": status,
                "response": "Use explicit restriction controls"
                if status
                else "Related feasible recipes",
            },
        }
    bundle = {
        "version": "ground-truth-v2",
        "seed": SEED,
        "cases": cases,
        "snapshot_sha256": sha,
        "snapshot_captured_at": snapshot["captured_at"],
        "constraints": {"budget": None, "pantry": [], "dietary": [], "explicit_exclusions": []},
        "model_revision": MODEL_REVISION,
        "baseline_index_sha256": hashlib.sha256(
            (ROOT.parents[1] / "app/data/semantic_vectors.json.gz").read_bytes()
        ).hexdigest(),
        "baseline_missing_vector_count": sum(
            fingerprint(recipe_text(recipes[rid])) not in index for rid in all_order
        ),
        "protocol_sha256": digest(
            (ROOT.parents[2] / "docs/research/ground-truth-pilot-protocol-v2.md").read_text(
                encoding="utf-8"
            )
        ),
        "documents": documents,
        "queries": queries,
    }
    bundle["id"] = digest(json.dumps(bundle, sort_keys=True, ensure_ascii=False))
    return bundle


def inventory(bundle):
    cases, queries = bundle["cases"], bundle["queries"]
    known = read(ROOT.parent / "cpu_distillation/input.json.gz")["queries"]
    consumed_texts = {q["text"].casefold() for q in known}
    consumed_anchors = {q["anchor_id"] for q in known}
    known_item = read(ROOT.parent / "known_item/final-input.json.gz")["queries"]
    old_development = read(ROOT.parent / "semantic_upgrade/queries-development.json")["groups"]
    older_texts = {q["text"].casefold() for q in known_item}
    older_texts.update(q["text"].casefold() for g in old_development for q in g["queries"])
    return {
        "bundle_id": bundle["id"],
        "cases": len(cases),
        "hypothesis_strata": dict(Counter(c["draft_stratum"] for c in cases)),
        "authorship": dict(Counter(c["authorship"] for c in cases)),
        "splits": dict(Counter(c["split"] for c in cases)),
        "groups": {
            split: len({c["group"] for c in cases if c["split"] == split})
            for split in ["development", "validation"]
        },
        "anchor_publishers": dict(
            Counter(
                bundle["documents"][str(c["anchor_id"])]["source"]
                for c in cases
                if c["draft_stratum"] == "apparently_answerable" and c["anchor_id"] is not None
            )
        ),
        "pooled_pairs": sum(len(q["pool"]) for q in queries.values()),
        "eligible_pairs": sum(len(q["eligible"]) for q in queries.values()),
        "human_judgments": 0,
        "adjudicated_queries": 0,
        "human_metrics": None,
        "consumed_distillation_exact_text_matches": [
            c["id"] for c in cases if c["text"].casefold() in consumed_texts
        ],
        "consumed_distillation_anchor_overlap": [
            c["id"] for c in cases if c["anchor_id"] in consumed_anchors
        ],
        "consumed_known_item_or_semantic_development_exact_matches": [
            c["id"] for c in cases if c["text"].casefold() in older_texts
        ],
        "consumed_known_item_anchor_overlap": [
            c["id"] for c in cases if c["anchor_id"] in {q["recipe_id"] for q in known_item}
        ],
        "exhaustive_packages": {
            c["id"]: len(queries[c["id"]]["pool"]) for c in cases if c["exhaustive_review"]
        },
        "serving_guard_cases": {
            qid: q["baseline"]["serving_guard"]
            for qid, q in queries.items()
            if q["baseline"]["serving_guard"]
        },
        "scope_replay": scope_summary(),
        "review_burden_at_90_seconds_per_pair_hours_per_assessor": round(
            sum(len(q["pool"]) for q in queries.values()) / 40, 2
        ),
        "burden_note": (
            "Planning assumption, not measured. Intent, source verification and adjudication "
            "add time; allow breaks and partial exports."
        ),
        "future_confirmation": (
            "Not authored or claimed sealed. Validation is inspectable "
            "and shares publishers/conditions."
        ),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    bundle = freeze()
    write(args.output, bundle)
    write(ROOT / "inventory.json", inventory(bundle))
    write(ROOT / "baseline-run.json", {qid: q["baseline"] for qid, q in bundle["queries"].items()})
    print(json.dumps(inventory(bundle), indent=2))
