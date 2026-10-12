"""Explicit bounded offline acquisition. Never run from CI or customer requests."""

import argparse
import hashlib
import json
import urllib.request
from pathlib import Path

MANIFEST = Path(__file__).with_name("source_files.json")
MAX_BYTES = 60_000_000


def download(destination: Path):
    destination.mkdir(parents=True, exist_ok=True)
    for item in json.loads(MANIFEST.read_text("utf-8")):
        if Path(item["file"]).name != item["file"] or item["bytes"] > MAX_BYTES:
            raise ValueError("Invalid bounded source manifest")
        target = destination / item["file"]
        if target.exists() and hashlib.sha256(target.read_bytes()).hexdigest() == item["sha256"]:
            continue
        request = urllib.request.Request(
            item["url"], headers={"User-Agent": "CraveWise-offline-research/0.7.1"}
        )
        with urllib.request.urlopen(request, timeout=60) as response:
            raw = response.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES or hashlib.sha256(raw).hexdigest() != item["sha256"]:
            raise ValueError(f"Source changed: {item['file']}; review a new revision explicitly")
        target.write_bytes(raw)
        print(item["file"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--destination", type=Path, required=True)
    args = parser.parse_args()
    download(args.destination)
