"""Freeze the reviewed 1,085-recipe release from the verified v4 replay."""

import argparse
import gzip
import hashlib
import json
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

from app.data.ingestion.mappings import CANONICAL
from research.everyday_sources import declared_diets, second_replay
from research.everyday_sources import second_replay_adjudicated as v4
from research.everyday_sources import second_replay_v3 as v3
from research.phase1.snapshot import encoded, load

HERE = Path(__file__).resolve().parent
SNAPSHOT = "reviewed-1085-catalog.json.gz"
REPORT = "reviewed-1085-feasibility.json"
VERSION = "everyday-source-coverage-second-reviewed"
V4_SNAPSHOT_SHA256 = "2f0b3e859aefbcbc3f501032ad04154747fc137b018965072238aa64585e61ca"
V4_REPORT_SHA256 = "9d630ab8016d96e520c1c3e75ca68eff36c6f2fda02cc5b46e8ba0c12abaefac"
DIET_PINS = {
    declared_diets.LEDGER: "151848d8536be6c2695540162b2d846b419ca413fd763c2540a2f4b9e5f2b136",
    Path(
        declared_diets.__file__
    ): "7c6fc7aacae999c7950a516af7cf17e96223466c42a34765ba89affe52f2384e",
}


def sha256(raw):
    return hashlib.sha256(raw).hexdigest()


def pinned(path, sha):
    raw = path.read_bytes()
    if sha256(raw) != sha:
        raise ValueError(f"Frozen release input changed: {path}")
    return raw


def verify_input_files(inputs):
    for name, expected in inputs["pinned_input_file_sha256"].items():
        pinned(v3.ROOT / name, expected)


def verify_delta(adjudicated, final, changes):
    """Compare the complete snapshots, allowing only the six audited tag additions."""
    remaining = {(row["source"], row["external_id"]): row for row in changes}
    if len(changes) != 6 or len(remaining) != 6:
        raise ValueError("Expected six distinct source-backed recipe changes")
    if (
        len(final["recipes"]) != 1085
        or final.keys() != adjudicated.keys()
        or any(final[key] != value for key, value in adjudicated.items() if key != "recipes")
        or final["recipes"][:927] != adjudicated["recipes"][:927]
    ):
        raise ValueError("Reviewed release altered the baseline or catalog metadata")
    delta = []
    for before, after in zip(adjudicated["recipes"][927:], final["recipes"][927:], strict=True):
        imp = before["import"]
        key = imp["source"], imp["external_id"]
        expected = before
        if change := remaining.pop(key, None):
            expected = deepcopy(before)
            recipe_id = before["recipe"]["id"]
            curation = expected["import"]["data"]["curation"]
            additions = change["added_tags"]
            if imp["data"]["original_source"]["sha256"] != change["original_sha256"]:
                raise ValueError(f"Reviewed source differs: {key}")
            curation["tags"] = sorted(curation["tags"] + additions)
            expected["tags"] = sorted(
                expected["tags"] + [{"name": tag, "recipe_id": recipe_id} for tag in additions],
                key=lambda tag: tag["name"],
            )
            delta.append({"recipe_id": recipe_id, **change})
        if after != expected:
            raise ValueError(f"Unexpected reviewed snapshot change: {key}")
    if remaining:
        raise ValueError(f"Missing reviewed recipes: {sorted(remaining)}")
    return delta


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--v4-snapshot", type=Path, required=True)
    parser.add_argument("--v4-report", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, default=HERE)
    args = parser.parse_args()
    if not __debug__:
        parser.error("Run with assertions enabled")
    snapshot_path, report_path = (args.output_dir / name for name in (SNAPSHOT, REPORT))
    if snapshot_path.exists() or report_path.exists():
        parser.error("Use an output directory without existing reviewed artifacts")

    raw_v4 = gzip.decompress(pinned(args.v4_snapshot, V4_SNAPSHOT_SHA256))
    adjudicated = json.loads(raw_v4)
    prior = json.loads(pinned(args.v4_report, V4_REPORT_SHA256))
    inputs = prior["operator_input"]
    verify_input_files(inputs)
    for path, expected in DIET_PINS.items():
        pinned(path, expected)
    baseline, baseline_hash = load(v3.BASELINE)
    bundle, evidence, ledger = v4.load_correction(baseline)
    if (
        prior["payload_sha256"] != sha256(raw_v4)
        or prior["snapshot_file_sha256"] != V4_SNAPSHOT_SHA256
        or prior["baseline_payload_sha256"] != baseline_hash
        or prior["correction_version"] != v4.VERSION
        or any(
            v3.hash_value(value) != inputs[name + "_sha256"]
            for name, value in (("bundle", bundle), ("evidence", evidence), ("ledger", ledger))
        )
    ):
        raise ValueError("Verified v4 replay and source evidence differ")
    reviewed, changes = declared_diets.apply_overlay(bundle, evidence)
    with patch.dict(CANONICAL, {row["name"]: row for row in reviewed["reviewed_identities"]}):
        snapshot, report = second_replay._replay_in_sqlite(baseline, reviewed)
    snapshot["environment"] = adjudicated["environment"]
    payload = json.dumps(snapshot, default=encoded, sort_keys=True, ensure_ascii=False).encode()
    final = json.loads(payload)
    delta = verify_delta(adjudicated, final, changes)
    if (
        any(final[k][: len(baseline[k])] != baseline[k] for k in ("recipes", "ingredients"))
        or report["prices_added"] != 0
    ):
        raise ValueError("Reviewed release altered baseline recipes or prices")

    compressed = gzip.compress(payload, mtime=0)
    report.update(
        correction_version=VERSION,
        payload_sha256=sha256(payload),
        snapshot_file_sha256=sha256(compressed),
        v4_snapshot_file_sha256=V4_SNAPSHOT_SHA256,
        v4_report_file_sha256=V4_REPORT_SHA256,
        v4_payload_sha256=sha256(raw_v4),
        baseline_payload_sha256=baseline_hash,
        exact_v4_delta=delta,
        changed_index_documents=v4.changed_index_documents(adjudicated, final),
        operator_input={
            **inputs,
            "reviewed_bundle_sha256": v3.hash_value(reviewed),
            "pinned_input_file_sha256": {
                **inputs["pinned_input_file_sha256"],
                **{path.relative_to(v3.ROOT).as_posix(): sha for path, sha in DIET_PINS.items()},
            },
        },
    )
    report_bytes = (json.dumps(report, indent=2, ensure_ascii=False) + "\n").encode()
    with report_path.open("xb") as output:
        output.write(report_bytes)
    temporary = snapshot_path.with_suffix(".tmp")
    with temporary.open("xb") as output:
        output.write(compressed)
    temporary.rename(snapshot_path)
    print(
        json.dumps(
            {
                "snapshot_file_sha256": report["snapshot_file_sha256"],
                "payload_sha256": report["payload_sha256"],
                "report_file_sha256": sha256(report_bytes),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
