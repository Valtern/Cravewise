"""Explicit public model provisioning, separate from offline request inference."""

import argparse
import hashlib
import json
from pathlib import Path

from app.services.craving_reranker import MODEL_FILES, MODEL_ID, MODEL_REVISION


def acquire(directory):
    import httpx

    directory.mkdir(parents=True, exist_ok=True)
    with httpx.Client(follow_redirects=True, timeout=180) as client:
        metadata = (
            client.get(
                f"https://huggingface.co/api/models/{MODEL_ID}/revision/{MODEL_REVISION}?blobs=true"
            )
            .raise_for_status()
            .json()
        )
        if metadata["sha"] != MODEL_REVISION:
            raise ValueError("Unexpected model revision")
        sources = {row["rfilename"]: row for row in metadata["siblings"]}
        manifest = {"model": MODEL_ID, "revision": MODEL_REVISION, "files": {}}
        for filename in [*MODEL_FILES, "config.json", "tokenizer_config.json", "README.md"]:
            record = sources[filename]
            if not 0 < record["size"] < 1_300_000_000:
                raise ValueError("Unexpected model file size")
            target = directory / filename
            if not target.exists():
                with (
                    client.stream(
                        "GET",
                        f"https://huggingface.co/{MODEL_ID}/resolve/{MODEL_REVISION}/{filename}",
                    ) as response,
                    target.open("wb") as output,
                ):
                    response.raise_for_status()
                    size = 0
                    for chunk in response.iter_bytes(1024 * 1024):
                        size += len(chunk)
                        if size > record["size"]:
                            raise ValueError("Model download exceeds expected size")
                        output.write(chunk)
            raw = target.read_bytes()
            sha = hashlib.sha256(raw).hexdigest()
            lfs = record.get("lfs", {}).get("sha256")
            blob = hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest()
            if len(raw) != record["size"] or (sha != lfs if lfs else blob != record["blobId"]):
                raise ValueError("Model publisher hash mismatch")
            if filename in MODEL_FILES and sha != MODEL_FILES[filename]:
                raise ValueError("Pinned model hash mismatch")
            manifest["files"][filename] = {"sha256": sha, "bytes": len(raw)}
            print(f"Verified {filename}: {len(raw)} bytes", flush=True)
        (directory / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model-dir", type=Path, default=Path(".semantic-reranker"))
    args = parser.parse_args()
    acquire(args.model_dir)
