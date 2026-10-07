"""Acquire pinned PUBLIC research snapshots into an explicit local cache, never CI.

These files support the documented investigation; none supplies deployment labels.
Downloading is opt-in. SHA-256 and Zenodo's published MD5 are checked before storage.
"""

import argparse
import hashlib
import json
from pathlib import Path
from urllib.request import Request, urlopen

DATASETS = {
    "foodbench-synonyms.txt": {
        "url": "https://zenodo.org/api/records/17798877/files/"
        "ingredient_synonyms_identification.txt/content",
        "sha256": "b04f5b05dd5f4f18e65c7c81cd81aca441f59773bd98f06461c51c787366807c",
        "md5": "03e5abdc959a49973db2b8ac8e491b0c",
        "max_bytes": 2_800_000,
        "license": "CC BY 4.0; Zenodo record 17798877 v1.0",
    },
    "foodon-synonyms.tsv": {
        "url": "https://raw.githubusercontent.com/FoodOntology/foodon/"
        "cd73540243a84bcd511a500d9a497d12d7dc02f6/foodon-synonyms.tsv",
        "sha256": "1900fb2c80d834287cfdd0b52a98957b18269e86c197617711bc3a5d8541deb2",
        "max_bytes": 10_100_000,
        "license": "FoodOn CC BY 4.0; imports retain their rights",
    },
}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True)
    args = parser.parse_args()
    args.cache.mkdir(parents=True, exist_ok=True)
    results = {}
    for name, item in DATASETS.items():
        target = args.cache / name
        if target.exists():
            payload = target.read_bytes()
        else:
            request = Request(item["url"], headers={"User-Agent": "CraveWise dataset review"})
            with urlopen(request, timeout=60) as response:
                payload = response.read(item["max_bytes"] + 1)
        if (
            len(payload) > item["max_bytes"]
            or hashlib.sha256(payload).hexdigest() != item["sha256"]
            or "md5" in item
            and hashlib.md5(payload).hexdigest() != item["md5"]
        ):
            raise ValueError("Public snapshot digest or size differs: " + name)
        if not target.exists():
            target.write_bytes(payload)
        results[name] = item | {"bytes": len(payload), "deployment_training_rows": 0}
    (args.cache / "acquisition.json").write_text(
        json.dumps(results, indent=2) + "\n", encoding="utf8"
    )
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
