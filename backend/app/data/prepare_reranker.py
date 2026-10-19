"""Explicit public model provisioning, separate from offline request inference."""

import argparse
import hashlib
import json
from pathlib import Path

from app.services.craving_reranker import MODEL_FILES, MODEL_ID, MODEL_REVISION


def acquire(directory, *, planner=False):
    import httpx

    model_id, revision, hashes = MODEL_ID, MODEL_REVISION, MODEL_FILES
    if planner:
        from app.services.craving_plan import MODEL_FILES as planner_files
        from app.services.craving_plan import MODEL_ID as planner_id
        from app.services.craving_plan import MODEL_REVISION as planner_revision

        model_id, revision, hashes = planner_id, planner_revision, planner_files
    directory.mkdir(parents=True, exist_ok=True)
    with httpx.Client(follow_redirects=True, timeout=180) as client:
        metadata = (
            client.get(
                f"https://huggingface.co/api/models/{model_id}/revision/{revision}?blobs=true"
            )
            .raise_for_status()
            .json()
        )
        if metadata["sha"] != revision:
            raise ValueError("Unexpected model revision")
        sources = {row["rfilename"]: row for row in metadata["siblings"]}
        manifest = {"model": model_id, "revision": revision, "files": {}}
        files = [*hashes, "config.json", "tokenizer_config.json", "README.md"]
        if planner:
            files.append("model.safetensors.index.json")
        for filename in files:
            record = sources[filename]
            if not 0 < record["size"] < (4_100_000_000 if planner else 1_300_000_000):
                raise ValueError("Unexpected model file size")
            target = directory / filename
            if not target.exists():
                with (
                    client.stream(
                        "GET",
                        f"https://huggingface.co/{model_id}/resolve/{revision}/{filename}",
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
            with target.open("rb") as source:
                sha = hashlib.file_digest(source, "sha256").hexdigest()
            lfs = record.get("lfs", {}).get("sha256")
            size = target.stat().st_size
            blob = (
                None
                if lfs
                else hashlib.sha1(f"blob {size}\0".encode() + target.read_bytes()).hexdigest()
            )
            if size != record["size"] or (sha != lfs if lfs else blob != record["blobId"]):
                raise ValueError("Model publisher hash mismatch")
            if filename in hashes and sha != hashes[filename]:
                raise ValueError("Pinned model hash mismatch")
            manifest["files"][filename] = {"sha256": sha, "bytes": size}
            print(f"Verified {filename}: {size} bytes", flush=True)
        (directory / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model-dir", type=Path, default=Path(".semantic-reranker"))
    parser.add_argument("--planner", action="store_true")
    args = parser.parse_args()
    acquire(args.model_dir, planner=args.planner)
