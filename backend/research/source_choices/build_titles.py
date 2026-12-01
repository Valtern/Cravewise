"""Derive the lookup from the original-name fields in two attributed source collections."""

import argparse
import json
import unicodedata
from pathlib import Path

from research.known_item.dataset import SNAPSHOT
from research.phase1.snapshot import load


def build():
    snapshot, _ = load(SNAPSHOT)
    names = {}
    for entry in snapshot["recipes"]:
        row = entry["import"]
        if not row or row["source"] not in {"howtocook", "hansik"}:
            continue
        source = row["data"]["original_source"]
        field = "name_original" if row["source"] == "howtocook" else "native_name"
        name = unicodedata.normalize("NFC", source[field].strip())
        names.setdefault(name, []).append([row["source"], row["content_hash"]])
    return json.dumps(names, sort_keys=True, ensure_ascii=False, indent=2) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path)
    options = parser.parse_args()
    options.path.write_bytes(build().encode())
