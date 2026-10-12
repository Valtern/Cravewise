"""Explicit offline/build-time model acquisition and catalog embedding generation."""

import argparse
import gzip
import hashlib
import json
import urllib.request
from pathlib import Path

from app.services.semantic import (
    INDEX_PATH,
    MODEL_FILES,
    MODEL_ID,
    MODEL_REVISION,
    REPRESENTATION,
    Encoder,
    fingerprint,
    recipe_text,
)


def download(directory: Path):
    directory.mkdir(parents=True, exist_ok=True)
    for name, (remote, expected) in MODEL_FILES.items():
        target = directory / name
        if target.exists() and hashlib.sha256(target.read_bytes()).hexdigest() == expected:
            continue
        url = f"https://huggingface.co/{MODEL_ID}/resolve/{MODEL_REVISION}/{remote}"
        with urllib.request.urlopen(url, timeout=120) as response:
            data = response.read(100_000_001)
        if hashlib.sha256(data).hexdigest() != expected:
            raise ValueError("Downloaded semantic model checksum mismatch")
        target.write_bytes(data)


def build(snapshot: Path, directory: Path, output: Path, *, base_index: Path | None = None):
    # Research hydration is only needed for offline generation, never serving.
    from research.phase1.snapshot import candidates, load

    data, snapshot_hash = load(snapshot)
    recipes = candidates(data)
    texts = sorted({recipe_text(recipe) for recipe in recipes})
    vectors = {}
    if base_index:
        base = json.loads(gzip.decompress(base_index.read_bytes()))
        if any(
            base[key] != value
            for key, value in (
                ("model_id", MODEL_ID),
                ("model_revision", MODEL_REVISION),
                ("representation", REPRESENTATION),
            )
        ):
            raise ValueError("Incompatible base semantic index")
        vectors = {
            fingerprint(t): base["vectors"][fingerprint(t)]
            for t in texts
            if fingerprint(t) in base["vectors"]
        }
    missing = [t for t in texts if fingerprint(t) not in vectors]
    encoder = Encoder(directory)
    for start in range(0, len(missing), 8):
        batch = missing[start : start + 8]
        for text, vector in zip(batch, encoder.encode(batch), strict=True):
            vectors[fingerprint(text)] = [round(float(value), 8) for value in vector]
    artifact = {
        "model_id": MODEL_ID,
        "model_revision": MODEL_REVISION,
        "representation": REPRESENTATION,
        "snapshot_sha256": snapshot_hash,
        "base_index_sha256": hashlib.sha256(base_index.read_bytes()).hexdigest()
        if base_index
        else None,
        "vectors": vectors,
    }
    output.write_bytes(gzip.compress(json.dumps(artifact, sort_keys=True).encode(), mtime=0))
    print(
        json.dumps(
            {
                "recipes": len(recipes),
                "vectors": len(vectors),
                "artifact_bytes": output.stat().st_size,
                "snapshot_sha256": snapshot_hash,
            }
        )
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model-dir", type=Path, required=True)
    parser.add_argument("--download", action="store_true")
    parser.add_argument("--snapshot", type=Path)
    parser.add_argument("--base-index", type=Path)
    parser.add_argument("--output", type=Path, default=INDEX_PATH)
    args = parser.parse_args()
    if args.download:
        download(args.model_dir)
    if args.snapshot:
        build(args.snapshot, args.model_dir, args.output, base_index=args.base_index)
