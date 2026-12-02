"""Carry validated primary generations across a re-curation with a byte-identical prompt."""

import argparse
from copy import deepcopy
from pathlib import Path

from research.culinary_cards import compiler


def reuse(old_sources, new_sources, checkpoint):
    old_by_key = {row["source_key"]: row for row in old_sources if row["source_key"]}
    if len(old_by_key) != sum(bool(row["source_key"]) for row in old_sources):
        raise ValueError("Original catalog contains duplicate source identities")
    if compiler.digest(checkpoint["provenance"]) != checkpoint["compiler_sha256"]:
        raise ValueError("Primary compiler provenance differs")
    if checkpoint["provenance"]["compiler_code_sha256"] != compiler.sha256(Path(compiler.__file__)):
        raise ValueError("Primary compiler code differs")
    rows = {}
    seen = set()
    pending = []
    for source in new_sources:
        key = source["source_key"]
        if key and key in seen:
            raise ValueError("Destination catalog contains duplicate source identities")
        seen.add(key)
        old = old_by_key.get(key)
        previous = checkpoint["rows"].get(str(old["recipe_id"])) if old else None
        if (
            not previous
            or not previous.get("card")
            or compiler.source_prompt(old) != compiler.source_prompt(source)
        ):
            pending.append(source["recipe_id"])
            continue
        card = previous["card"]
        if (
            card["source_key"] != key
            or card["recipe_id"] != old["recipe_id"]
            or card["source_sha256"] != compiler.digest(old)
        ):
            raise ValueError(f"Primary generation source differs: {key}")
        record = deepcopy(previous)
        record["card"].update(recipe_id=source["recipe_id"], source_sha256=compiler.digest(source))
        rows[str(source["recipe_id"])] = record
    return {**checkpoint, "rows": rows}, pending


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("old-snapshot", "snapshot", "checkpoint", "output", "report"):
        parser.add_argument("--" + name, required=True, type=Path)
    args = parser.parse_args()
    if args.output.exists() or args.report.exists() or args.output == args.report:
        parser.error("Use new distinct output and report paths")
    result, pending = reuse(
        compiler.catalog_sources(compiler.read_json(args.old_snapshot)),
        compiler.catalog_sources(compiler.read_json(args.snapshot)),
        compiler.read_json(args.checkpoint),
    )
    compiler.write_atomic(args.output, result)
    compiler.write_atomic(
        args.report,
        {
            "original_snapshot_sha256": compiler.sha256(args.old_snapshot),
            "destination_snapshot_sha256": compiler.sha256(args.snapshot),
            "original_checkpoint_sha256": compiler.sha256(args.checkpoint),
            "seed_checkpoint_sha256": compiler.sha256(args.output),
            "same_source_and_prompt_rows": len(result["rows"]),
            "pending_recipe_ids": pending,
            "shared_prior_gpu_batch_seconds": sum(b["seconds"] for b in result["batches"]),
        },
    )
