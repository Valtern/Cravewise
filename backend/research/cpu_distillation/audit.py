"""Preselect a factual training audit without reading any teacher predictions."""

import argparse
from pathlib import Path

from research.cpu_distillation.data import SEED, digest, read, write


def prepare(directory):
    payload = read(directory / "payload.json.gz")
    documents = payload["documents"]
    training = [q for q in payload["queries"] if q["split"] == "train"]
    selected, used_groups = [], set()
    for suffix in range(3):
        count = 0
        for query in sorted(training, key=lambda q: digest([SEED, q["id"]])):
            if not query["id"].endswith(f"-{suffix}") or query["group"] in used_groups:
                continue
            order = [
                rid
                for rid in payload["baseline_orders"][query["id"]]
                if documents[str(rid)]["split"] == "train"
                and documents[str(rid)]["source"] in {"basedcooking", "howtocook"}
            ]
            rid = (
                query["anchor_id"]
                if count % 2 == 0
                else next(rid for rid in order[:8] if rid != query["anchor_id"])
            )
            selected.append((query, rid, "anchor" if count % 2 == 0 else "baseline_hard"))
            used_groups.add(query["group"])
            count += 1
            if count == 8:
                break
    if len(selected) != 24:
        raise ValueError("Insufficient distinct training groups for audit")
    cases = []
    for query, rid, role in sorted(
        selected, key=lambda row: digest(["blind", row[0]["id"], row[1]])
    ):
        document = documents[str(rid)]
        cases.append(
            {
                "id": digest([query["id"], rid])[:12],
                "qid": query["id"],
                "rid": rid,
                "role": role,
                "query": query["text"],
                "name": document["name"],
                "evidence": document["evidence"],
                "source_url": document["source_url"],
            }
        )
    write(
        directory / "audit-blind.json",
        {
            "method": "Preselected without teacher predictions; eight per style, 24 distinct "
            "recipe groups, 12 anchors/12 baseline-hard candidates; "
            "primary AI, not human validation",
            "payload_sha256": digest((directory / "payload.json.gz").read_bytes()),
            "teacher_predictions_accessed_for_selection": False,
            "cases": cases,
        },
    )
    print({"cases": len(cases), "human_records": 0})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, required=True)
    prepare(parser.parse_args().directory)
