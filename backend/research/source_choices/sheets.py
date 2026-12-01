"""Create deterministic, mode-blinded evaluation sheets with the full stored procedure."""

import argparse
import hashlib
import json
from pathlib import Path

from app.services.source_evidence import source_text
from research.cpu_distillation.data import read
from research.known_item.dataset import frozen_catalog

ROOT = Path(__file__).parent


def key(query_id, recipe_id):
    return hashlib.sha256(f"choice-review-v1/{query_id}/{recipe_id}".encode()).hexdigest()[:12]


def sheets(destination):
    cases = {c["id"]: c for c in read(ROOT / "fresh.json")}
    results = read(ROOT / "rankings.json.gz")
    _, sha, recipes, eligible = frozen_catalog()
    assert sha == results["snapshot_sha256"] and eligible == results["eligible"]
    groups = [[] for _ in range(8)]
    for idx, row in enumerate(results["rows"]):
        ids = set(row["ordinary"]["order"][:5] + row["experimental"]["order"][:5])
        cards = [{"key": key(row["id"], rid), "text": source_text(recipes[rid])} for rid in ids]
        groups[idx % 8].append(
            {
                "id": row["id"],
                "query": cases[row["id"]]["query"],
                "cards": sorted(cards, key=lambda c: c["key"]),
            }
        )
    for index, group in enumerate(groups):
        (destination / f"cards-{index}.json").write_text(
            json.dumps(group, ensure_ascii=False), encoding="utf-8"
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    sheets(parser.parse_args().destination)
