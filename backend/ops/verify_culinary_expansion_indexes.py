"""Verify standalone expansion indexes against the frozen catalog and serving indexes."""

import argparse
import base64
import gzip
import hashlib
import io
import json
from pathlib import Path

import numpy as np

from app.services import semantic, source_evidence
from app.services.source_aware import INDEX_PATH as SOURCE_PATH
from ops.promote_culinary_expansion import load_release
from research.phase1.snapshot import candidates

ORDINARY_SHA256 = "c31dfe6387812c3e585b45f8b3645b80f3edf9d18e383ef5983df97b1eb39d27"
SOURCE_SHA256 = "3aa8ac809447aa088553da2951e4202de0f527a7d0b512a2111bf84140d9012b"


def _read(path, expected=None, *, source=False):
    if source:
        with path.open("rb") as stream:
            content = stream.read(8 * 1024**2 + 1)
        if len(content) > 8 * 1024**2:
            raise ValueError("Compressed source index exceeds serving bounds")
    else:
        content = path.read_bytes()
    digest = hashlib.sha256(content).hexdigest()
    if expected and digest != expected:
        raise ValueError(f"Frozen serving index differs: {path}")
    if source:
        with gzip.GzipFile(fileobj=io.BytesIO(content)) as stream:
            raw = stream.read(32 * 1024**2 + 1)
        if len(raw) > 32 * 1024**2:
            raise ValueError("Source index exceeds serving bounds")
    else:
        raw = gzip.decompress(content)
    return json.loads(raw), {
        "sha256": digest,
        "compressed_bytes": len(content),
        "expanded_bytes": len(raw),
    }


def _validate_vectors(vectors, count):
    if (
        vectors.shape != (count, 384)
        or not np.isfinite(vectors).all()
        or not np.allclose(np.linalg.norm(vectors, axis=1), 1, atol=1e-4)
    ):
        raise ValueError("Invalid serving vectors")


def _ordinary_keys(recipes):
    return {semantic.fingerprint(semantic.recipe_text(recipe)) for recipe in recipes}


def _verify_ordinary(path, base, baseline, full, snapshot_hash):
    old, _ = _read(base, ORDINARY_SHA256)
    new, sizes = _read(path)
    old_vectors, new_vectors = old["vectors"], new["vectors"]
    if (
        new["model_id"] != semantic.MODEL_ID
        or new["model_revision"] != semantic.MODEL_REVISION
        or new["representation"] != semantic.REPRESENTATION
        or new.get("base_index_sha256") != ORDINARY_SHA256
        or new.get("snapshot_sha256") != snapshot_hash
        or old_vectors.keys() != _ordinary_keys(baseline)
        or new_vectors.keys() != _ordinary_keys(full)
        or len(new_vectors) != len(full)
        or any(new_vectors[k] != row for k, row in old_vectors.items())
    ):
        raise ValueError("Ordinary coverage, lineage or preserved vectors differ")
    # Check binary float representations too, including the sign of zero.
    _validate_vectors(np.asarray(list(new_vectors.values()), dtype=np.float32), len(new_vectors))
    for key, row in old_vectors.items():
        actual = np.asarray(new_vectors[key], dtype="<f4").tobytes()
        if actual != np.asarray(row, dtype="<f4").tobytes():
            raise ValueError("Ordinary old vector bytes differ")
    return sizes | {"keys": len(new_vectors), "old_vectors_exact": len(old_vectors)}


def _source_documents(recipes):
    texts = (source_evidence.source_text(recipe) for recipe in recipes)
    return {source_evidence.fingerprint(text): text for text in texts}


def _verify_source(path, base, baseline, full, snapshot_hash):
    old, _ = _read(base, SOURCE_SHA256, source=True)
    new, sizes = _read(path, source=True)
    old_records, new_records = old["records"], new["records"]
    if (
        new["model_revision"] != semantic.MODEL_REVISION
        or new["representation"] != source_evidence.REPRESENTATION
        or new.get("snapshot_sha256") != snapshot_hash
        or old_records.keys() != _source_documents(baseline).keys()
        or len(new_records) != len(full)
        or any(new_records.get(k) != row for k, row in old_records.items())
    ):
        raise ValueError("Source-Aware representation, lineage or old window metadata differ")
    if {k: row["text"] for k, row in new_records.items()} != _source_documents(full):
        raise ValueError("Source-Aware coverage or source text differs")
    old_bytes = base64.b64decode(old["vectors"], validate=True)
    new_bytes = base64.b64decode(new["vectors"], validate=True)
    stride = 384 * 4
    if new_bytes[: len(old_bytes)] != old_bytes:
        raise ValueError("Source-Aware old window vector bytes differ")

    indices = []
    for row in new_records.values():
        length = len(row["text"])
        ranges = [row["ending"], *(window[:2] for window in row["windows"])]
        if (
            not row["windows"]
            or not 0 < row["overview_end"] <= length <= source_evidence.MAX_SOURCE_CHARS
            or not all(0 <= a < b <= length for a, b in ranges)
        ):
            raise ValueError("Invalid Source-Aware window metadata")
        indices.extend(index for _, _, index in row["windows"])
    if sorted(indices) != list(range(len(indices))) or len(new_bytes) != len(indices) * stride:
        raise ValueError("Missing, duplicated or unreachable Source-Aware window vectors")
    _validate_vectors(np.frombuffer(new_bytes, dtype="<f4").reshape(-1, 384), len(indices))
    return sizes | {
        "keys": len(new_records),
        "windows": len(indices),
        "old_records_exact": len(old_records),
        "old_window_vectors_exact": len(old_bytes) // stride,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence-dir", type=Path, required=True)
    parser.add_argument("--index-dir", type=Path, required=True)
    parser.add_argument("--ordinary-base", type=Path, default=semantic.INDEX_PATH)
    parser.add_argument("--source-base", type=Path, default=SOURCE_PATH)
    args = parser.parse_args()
    release = load_release(args.evidence_dir)
    baseline, full = candidates(release.baseline), candidates(release.final)
    snapshot_hash = release.snapshot_sha256
    ordinary = _verify_ordinary(
        args.index_dir / semantic.INDEX_PATH.name, args.ordinary_base, baseline, full, snapshot_hash
    )
    source = _verify_source(
        args.index_dir / SOURCE_PATH.name, args.source_base, baseline, full, snapshot_hash
    )
    print(
        json.dumps(
            {
                "snapshot_payload_sha256": snapshot_hash,
                "serving_base_sha256": {"ordinary": ORDINARY_SHA256, "source_aware": SOURCE_SHA256},
                "ordinary": ordinary,
                "source_aware": source,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
