"""Deterministic source sampling and strict, rank-independent synthetic-query checks."""

import argparse
import hashlib
import json
import re
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

from app.services.craving_reranker import recipe_evidence
from app.services.semantic import Encoder, query_status, recipe_text, score_documents
from research.phase1.snapshot import candidates, load
from research.semantic_upgrade.experiment import eligible_orders, write
from research.semantic_upgrade.metrics import read

ROOT = Path(__file__).parent
BACKEND = ROOT.parents[1]
SNAPSHOT = ROOT.parent / "asian_catalog/catalog_expanded.json.gz"
SEED = "cravewise-known-item-20261019-v1"
GENERIC = set(
    (
        "bread rice chicken beef salad soup pizza pasta fish pork "
        "noodles tofu potatoes beans eggs cake crayfish"
    ).split()
)


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def choose(ids, *, size=120, development=24):
    if len(ids) != len(set(ids)) or not 0 < development < size <= len(ids):
        raise ValueError("Invalid sampling frame or split")
    sampled = sorted(ids, key=lambda rid: digest(f"{SEED}:sample:{rid}"))[:size]
    dev = set(sorted(sampled, key=lambda rid: digest(f"{SEED}:split:{rid}"))[:development])
    return {rid: "development" if rid in dev else "final" for rid in sorted(sampled)}


def frozen_catalog():
    snapshot, sha = load(SNAPSHOT)
    recipes = candidates(snapshot)
    capture = datetime.fromisoformat(snapshot["captured_at"])

    class Frozen(datetime):
        @classmethod
        def now(cls, tz=None):
            return capture.astimezone(tz) if tz else capture.replace(tzinfo=None)

    with patch("app.services.recommendations.datetime", Frozen):
        order = eligible_orders(recipes, {"all"})["all"]
    return snapshot, sha, {r.id: r for r in recipes}, order


def sample(output):
    snapshot, sha, by_id, order = frozen_catalog()
    split = choose(order)
    records = []
    for rid, part in split.items():
        recipe = by_id[rid]
        data = recipe.import_record.data
        evidence = recipe_evidence(recipe)
        records.append(
            {
                "recipe_id": rid,
                "split": part,
                "name": recipe.name,
                "category": data.get("quality_review", {}).get("category", "unknown"),
                "source": data.get("source", "unknown"),
                "source_url": recipe.import_record.source_url,
                "evidence": evidence,
                "evidence_sha256": digest(evidence),
            }
        )
    write(
        output,
        {
            "version": "known-item-v1",
            "seed": SEED,
            "snapshot_sha256": sha,
            "snapshot_captured_at": snapshot["captured_at"],
            "feasible_ids": order,
            "constraints": {"budget": None, "recipe_scope": "all", "other_filters": "empty"},
            "records": records,
        },
        compressed=True,
    )
    print(
        json.dumps(
            {"sampled": len(records), "feasible": len(order), "development": 24, "final": 96}
        )
    )


def normalized(text):
    return " ".join(re.findall(r"[\w]+", text.casefold()))


def validate_pair(pair, source):
    if pair["recipe_id"] != source["recipe_id"] or set(pair) != {"recipe_id", "vague", "complex"}:
        raise ValueError("Unexpected recipe or fields")
    for kind, limits, counts in [("vague", (7, 22), (1, 2)), ("complex", (16, 42), (3, 5))]:
        row = pair[kind]
        text = row["text"]
        if not isinstance(text, str) or not limits[0] <= len(text.split()) <= limits[1]:
            raise ValueError(f"Invalid {kind} word count")
        if query_status(text):
            raise ValueError("Generated query hits a serving guard")
        title = normalized(source["name"])
        if title not in GENERIC and f" {title} " in f" {normalized(text)} ":
            raise ValueError("Recipe title revealed")
        conditions = row["conditions"]
        if not counts[0] <= len(conditions) <= counts[1]:
            raise ValueError("Invalid condition count")
        for condition in conditions:
            if not isinstance(condition["claim"], str) or not condition["claim"].strip():
                raise ValueError("Missing claim")
            quote = condition["quote"]
            if not isinstance(quote, str) or len(quote) < 3 or quote not in source["evidence"]:
                raise ValueError("Unsupported source quote")
        if len({(c["claim"], c["quote"]) for c in conditions}) != len(conditions):
            raise ValueError("Duplicate condition")
    core = {(c["claim"], c["quote"]) for c in pair["vague"]["conditions"]}
    expanded = {(c["claim"], c["quote"]) for c in pair["complex"]["conditions"]}
    if not core <= expanded:
        raise ValueError("Complex query lost its quoted core")
    if len(pair["complex"]["text"].split()) <= len(pair["vague"]["text"].split()):
        raise ValueError("Complex query must add specificity")


def prepare(sample_path, pairs_path, split, output):
    frozen = read(sample_path)
    _, sha, by_id, order = frozen_catalog()
    if frozen["snapshot_sha256"] != sha or frozen["feasible_ids"] != order:
        raise ValueError("Changed catalog or Phase 1")
    records = {r["recipe_id"]: r for r in frozen["records"] if r["split"] == split}
    pairs = read(pairs_path)["pairs"]
    if len(pairs) != len(records) or {p["recipe_id"] for p in pairs} != set(records):
        raise ValueError("Incomplete recipe split")
    # Use the real serving scorer (einsum, six-decimal ties, Phase 1 order).
    from app.services import semantic

    encoder = Encoder(BACKEND / ".semantic-model")
    texts = [recipe_text(by_id[rid]) for rid in order]
    queries = []
    for pair in sorted(pairs, key=lambda p: p["recipe_id"]):
        record = records[pair["recipe_id"]]
        validate_pair(pair, record)
        for kind in ["vague", "complex"]:
            text = pair[kind]["text"]
            with patch.object(semantic, "query_vector", return_value=encoder.encode([text])[0]):
                scores = score_documents(text, texts)
            baseline = [
                rid
                for _, rid in sorted(
                    zip([-x[0] for x in scores], order, strict=True), key=lambda x: x[0]
                )
            ]
            queries.append(
                {
                    "id": f"r{record['recipe_id']}-{kind}",
                    "recipe_id": record["recipe_id"],
                    "group": str(record["recipe_id"]),
                    "split": split,
                    "kind": kind,
                    "category": record["category"],
                    "source": record["source"],
                    "scope": "all",
                    "language": "en",
                    "text": text,
                    "conditions": pair[kind]["conditions"],
                    "baseline": baseline,
                    "serving_guard": query_status(text),
                }
            )
    if len({q["text"].casefold() for q in queries}) != len(queries):
        raise ValueError("Duplicate queries")
    write(
        output,
        {
            "snapshot_sha256": sha,
            "scope_counts": {"all": len(order)},
            "sample_sha256": hashlib.sha256(Path(sample_path).read_bytes()).hexdigest(),
            "pairs_sha256": hashlib.sha256(Path(pairs_path).read_bytes()).hexdigest(),
            "evidence_class": "Gemini synthetic known-item queries; not user logs or human gold",
            "documents": {
                str(rid): {
                    "name": by_id[rid].name,
                    "text": recipe_evidence(by_id[rid]),
                    "source_url": by_id[rid].import_record.source_url,
                }
                for rid in order
            },
            "queries": queries,
        },
        compressed=True,
    )
    print(json.dumps({"split": split, "queries": len(queries), "feasible": len(order)}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["sample", "prepare"])
    parser.add_argument("--sample", type=Path, default=ROOT / "sample.json.gz")
    parser.add_argument("--pairs", type=Path)
    parser.add_argument("--split", choices=["development", "final"])
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.action == "sample":
        sample(args.output)
    else:
        prepare(args.sample, args.pairs, args.split, args.output)
