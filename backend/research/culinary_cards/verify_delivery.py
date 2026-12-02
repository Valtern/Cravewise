"""Compare release inputs with the original catalog and its two serving indexes."""

import argparse
import base64
import gzip
import hashlib
import json
from collections import Counter
from pathlib import Path

import numpy as np

from app.services import semantic, source_evidence
from research.phase1.snapshot import candidates, load

BASELINE = Path(__file__).resolve().parents[1] / "asian_catalog/catalog_expanded.json.gz"


def by_key(rows, key):
    indexed = {row[key]: row for row in rows}
    if len(indexed) != len(rows):
        raise ValueError(f"Duplicate {key}")
    return indexed


def verify_sources(before, after):
    old_recipes = {r["recipe"]["id"]: r for r in before["recipes"]}
    new_recipes = {r["recipe"]["id"]: r for r in after["recipes"]}
    if len(new_recipes) != len(after["recipes"]) or not old_recipes.keys() <= new_recipes.keys():
        raise ValueError("A recipe ID was lost or reused")
    quantities_recovered = 0
    for rid, old in old_recipes.items():
        new = new_recipes[rid]
        if old["recipe"] != new["recipe"]:
            raise ValueError(f"Changed original recipe {rid}")
        for key in ("source", "external_id", "content_hash", "source_url"):
            if old["import"][key] != new["import"][key]:
                raise ValueError(f"Changed source identity for recipe {rid}: {key}")
        # Operational reviews and estimates can be appended to the import. The
        # original publication, normalization decisions and attribution are evidence.
        for key, value in old["import"]["data"].items():
            if (
                key not in {"curation", "quantity_estimates"}
                and new["import"]["data"].get(key) != value
            ):
                raise ValueError(f"Changed original import evidence for recipe {rid}: {key}")
        old_lines = by_key(old["lines"], "ingredient_id")
        new_lines = by_key(new["lines"], "ingredient_id")
        if old_lines.keys() != new_lines.keys():
            raise ValueError(f"Changed ingredient membership for recipe {rid}")
        for iid, line in old_lines.items():
            updated = new_lines[iid]
            for key, value in line.items():
                if key == "quantity" and value is None and updated[key] is not None:
                    quantities_recovered += 1
                elif updated[key] != value:
                    raise ValueError(f"Changed original ingredient {rid}/{iid}: {key}")
    existing = {r["ingredient"]["id"]: r for r in before["ingredients"]}
    current = {r["ingredient"]["id"]: r for r in after["ingredients"]}
    for iid, row in existing.items():
        new = current[iid]
        if row["ingredient"] != new["ingredient"]:
            raise ValueError(f"Changed canonical ingredient {iid}")
        if sorted(row["prices"], key=lambda p: p["price"]["id"]) != sorted(
            new["prices"], key=lambda p: p["price"]["id"]
        ):
            raise ValueError(f"Changed price or its supporting evidence for ingredient {iid}")
    return {
        "original_recipes_preserved": len(old_recipes),
        "original_ingredient_rows_preserved": sum(len(r["lines"]) for r in old_recipes.values()),
        "original_prices_and_evidence_preserved": sum(len(r["prices"]) for r in existing.values()),
        "null_to_known_quantities": quantities_recovered,
        "additions_by_source": dict(
            Counter(
                new_recipes[rid]["import"]["source"]
                for rid in new_recipes.keys() - old_recipes.keys()
            )
        ),
    }


def read_index(path):
    with gzip.open(path, "rt", encoding="utf-8") as stream:
        return json.load(stream)


def verify_indexes(snapshot, ordinary_path, source_path, previous_ordinary, previous_source):
    rows = candidates(snapshot)
    ordinary = read_index(ordinary_path)["vectors"]
    contextual = read_index(source_path)
    if {semantic.fingerprint(semantic.recipe_text(r)) for r in rows} != ordinary.keys():
        raise ValueError("Ordinary index differs from the activated recipe set")
    if {source_evidence.fingerprint(source_evidence.source_text(r)) for r in rows} != contextual[
        "records"
    ].keys():
        raise ValueError("Source-aware index differs from the activated recipe set")
    baseline = read_index(previous_ordinary)["vectors"]
    for key, vector in baseline.items():
        if ordinary.get(key) != vector:
            raise ValueError(f"Changed historical Ordinary vector {key}")
    previous = read_index(previous_source)

    def matrix(data):
        return np.frombuffer(base64.b64decode(data["vectors"], validate=True), dtype="<f4").reshape(
            -1, 384
        )

    old_matrix, new_matrix = matrix(previous), matrix(contextual)
    for key, original in previous["records"].items():
        current = contextual["records"][key]
        old_offsets = [w[2] for w in original["windows"]]
        new_offsets = [w[2] for w in current["windows"]]
        if {**original, "windows": [w[:2] for w in original["windows"]]} != {
            **current,
            "windows": [w[:2] for w in current["windows"]],
        } or not np.array_equal(old_matrix[old_offsets], new_matrix[new_offsets]):
            raise ValueError(f"Historical source windows or vectors changed for {key}")
    return {
        "ordinary_documents": len(ordinary),
        "source_aware_documents": len(contextual["records"]),
        "historical_ordinary_vectors_unchanged": len(baseline),
        "historical_source_vectors_unchanged": len(old_matrix),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    parser.add_argument(
        "--indexes",
        nargs=4,
        type=Path,
        metavar=("ORDINARY", "SOURCE", "OLD_ORDINARY", "OLD_SOURCE"),
    )
    args = parser.parse_args()
    before, old_hash = load(BASELINE)
    after, new_hash = load(args.snapshot)
    report = {"before_sha256": old_hash, "after_sha256": new_hash, **verify_sources(before, after)}
    if args.indexes:
        report.update(verify_indexes(after, *args.indexes))
        report["serving_index_sha256"] = [
            hashlib.sha256(p.read_bytes()).hexdigest() for p in args.indexes[:2]
        ]
    print(json.dumps(report, indent=2))
