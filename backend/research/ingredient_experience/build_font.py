"""Rebuild the optional catalog glyph asset with FontTools 4.60.1.

Pass an upstream NotoSansCJKtc-Regular.otf and a checkout root. No network calls.
The source/license/checksums are recorded in assets/fonts/README.md.
"""

import argparse
import json
from pathlib import Path


def main():
    from fontTools import subset
    from fontTools.ttLib import TTFont

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("root", type=Path)
    args = parser.parse_args()
    catalog = json.loads(
        (args.root / "backend/app/data/ingredient_presentation.json").read_text(encoding="utf-8")
    )
    characters = {ord(c) for c in json.dumps(catalog, ensure_ascii=False) if ord(c) > 127}
    font = TTFont(args.source, recalcTimestamp=False)
    missing = characters - font.getBestCmap().keys()
    if missing:
        raise ValueError(f"Source lacks catalog glyphs: {sorted(missing)}")
    options = subset.Options()
    options.recalc_timestamp = False
    worker = subset.Subsetter(options=options)
    worker.populate(unicodes=characters)
    worker.subset(font)
    # Give the modified font its own family; preserve upstream copyright/license.
    for record in font["name"].names:
        if record.nameID in {1, 3, 4, 6, 16}:
            record.string = "CraveWiseCatalog".encode(record.getEncoding())
    target = args.root / "assets/fonts/CraveWiseCatalog.otf"
    target.parent.mkdir(parents=True, exist_ok=True)
    font.save(target)
    print(json.dumps({"characters": len(characters), "bytes": target.stat().st_size}))


if __name__ == "__main__":
    main()
