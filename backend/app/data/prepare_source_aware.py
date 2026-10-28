"""Explicit build/offline provisioning; never imported for request-time acquisition."""

import argparse
import base64
import gzip
import hashlib
import json
import urllib.request
from pathlib import Path

import numpy as np

from app.services.semantic import MODEL_REVISION, Encoder
from app.services.source_evidence import REPRESENTATION, fingerprint, source_text, spans
from app.services.source_nli import MODEL_FILES, MODEL_ID
from app.services.source_nli import MODEL_REVISION as NLI_REVISION


def download(directory):
    directory.mkdir(parents=True, exist_ok=True)
    for name, (remote, expected) in MODEL_FILES.items():
        target = directory / name
        if target.exists():
            with target.open("rb") as source:
                if hashlib.file_digest(source, "sha256").hexdigest() == expected:
                    continue
        temporary = target.with_suffix(target.suffix + ".download")
        try:
            url = f"https://huggingface.co/{MODEL_ID}/resolve/{NLI_REVISION}/{remote}"
            with urllib.request.urlopen(url, timeout=120) as response, temporary.open("wb") as out:
                total = 0
                while chunk := response.read(1024 * 1024):
                    total += len(chunk)
                    if total > 90_000_000:
                        raise ValueError("Source model download exceeds bound")
                    out.write(chunk)
            with temporary.open("rb") as source:
                if hashlib.file_digest(source, "sha256").hexdigest() != expected:
                    raise ValueError("Source model checksum mismatch")
            temporary.replace(target)
        finally:
            temporary.unlink(missing_ok=True)


def build(snapshot, model_directory, output):
    from tokenizers import Tokenizer

    from research.phase1.snapshot import candidates, load

    data, snapshot_sha = load(snapshot)
    recipes = candidates(data)
    encoder = Encoder(model_directory)
    tokenizer = Tokenizer.from_file(str(model_directory / "tokenizer.json"))
    tokenizer.no_padding()
    tokenizer.no_truncation()
    records, vectors = {}, []
    for recipe in sorted(recipes, key=lambda r: r.id):
        text = source_text(recipe)
        key = fingerprint(text)
        if key in records:
            continue
        record = {"text": text, **spans(text, tokenizer)}
        rows = []
        for a, b in record["windows"]:
            passage = f"{recipe.name[:80]}. {text[a:b]}"
            if len(tokenizer.encode(passage).ids) > 256:
                raise ValueError(f"Offline source window would truncate: {recipe.id}")
            # Single-window quantized inference is independent of batch padding.
            vector = encoder.encode([passage])[0]
            rows.append((a, b, len(vectors)))
            vectors.append(vector)
        record["windows"] = rows
        records[key] = record
    matrix = np.around(np.asarray(vectors, dtype="<f4"), decimals=8)
    result = {
        "representation": REPRESENTATION,
        "model_revision": MODEL_REVISION,
        "snapshot_sha256": snapshot_sha,
        "records": records,
        "vectors": base64.b64encode(matrix.tobytes()).decode(),
    }
    raw = (json.dumps(result, sort_keys=True, separators=(",", ":")) + "\n").encode()
    if len(raw) > 32 * 1024 * 1024:
        raise ValueError("Source index exceeds serving budget")
    output.write_bytes(gzip.compress(raw, mtime=0))
    print(
        json.dumps(
            {
                "records": len(records),
                "windows": len(vectors),
                "expanded_bytes": len(raw),
                "bytes": output.stat().st_size,
                "sha256": hashlib.sha256(output.read_bytes()).hexdigest(),
                "snapshot_sha256": snapshot_sha,
            }
        )
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--download", action="store_true")
    p.add_argument("--model-dir", type=Path)
    p.add_argument("--encoder-dir", type=Path)
    p.add_argument("--snapshot", type=Path)
    p.add_argument("--output", type=Path)
    a = p.parse_args()
    if a.download:
        download(a.model_dir)
    if a.snapshot:
        build(a.snapshot, a.encoder_dir, a.output)
