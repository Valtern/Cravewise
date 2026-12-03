"""Withhold generated filling roles when the authored recipe gives no construction cue."""

import argparse
import re
from pathlib import Path

from research.culinary_cards import compiler
from research.culinary_cards.audit import verify_cards

# Necessary cues for a filling. A match does not certify the component identity.
# Avoid bare "fill" (often a pot of water), "wrap" (plastic wrap), and "roll" (dough).
FILLING_CUE = re.compile(
    r"\b(?:fillings?|stuffed|stuffing|filled|enclosed?|encas(?:e|ed)|sandwich(?:ed)?)\b"
    r"|\b(?:fill|stuff)\s+(?:the |each |a |an )?[^.!?\n]{1,60}\s+with\b"
    r"|\b(?:fold|wrap)\b[^.!?\n]{0,65}\b(?:around|over the mixture|over the filling)\b"
    r"|(?:内馅|內餡|馅料|餡料|包入|包进|包進|包み込|具を包|具を詰|あんを包|속을 채|소를 넣|속재료)",
    re.IGNORECASE,
)


def filter_roles(source, card):
    facet = card["facets"]["component_roles"]
    roles = facet["value"] or []
    fillings = [pair for pair in roles if pair["role"] == "filling"]
    if not fillings:
        return card, []
    construction = "\n".join(
        (source["title"], source.get("native_title") or "", source["instructions"])
    )
    if FILLING_CUE.search(construction):
        return card, []
    remaining = [pair for pair in roles if pair["role"] != "filling"]
    new_facet = (
        dict(facet, value=remaining) if remaining else {"value": None, "evidence_tier": "unknown"}
    )
    updated = dict(card, facets={**card["facets"], "component_roles": new_facet})
    return updated, fillings


def build(snapshot_path, cards_path, output, report):
    if len({p.resolve() for p in (snapshot_path, cards_path, output, report)}) != 4:
        raise ValueError("Use separate source, original card, reviewed card and report paths")
    source_rows = compiler.catalog_sources(compiler.read_json(snapshot_path))
    original = compiler.read_json(cards_path)
    cards = original["cards"]
    verify_cards(source_rows, cards)
    reviewed = []
    removals = []
    for source, card in zip(source_rows, cards, strict=True):
        updated, withheld = filter_roles(source, card)
        reviewed.append(updated)
        if withheld:
            removals.append(
                {
                    "source_key": source["source_key"],
                    "source_sha256": card["source_sha256"],
                    "withheld": withheld,
                }
            )
    verify_cards(source_rows, reviewed)
    compiler.write_atomic(output, {**original, "cards": reviewed})
    compiler.write_atomic(
        report,
        {
            "policy": "filling-construction-cue-v1",
            "snapshot_sha256": compiler.sha256(snapshot_path),
            "original_cards_sha256": compiler.sha256(cards_path),
            "reviewed_cards_sha256": compiler.sha256(output),
            "catalog_size": len(cards),
            "changed_cards": len(removals),
            "withheld_roles": sum(len(row["withheld"]) for row in removals),
            "removals": removals,
        },
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("snapshot", "cards", "output", "report"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    build(args.snapshot, args.cards, args.output, args.report)
