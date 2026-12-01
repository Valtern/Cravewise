"""Blind the union before model scores exist, including repeat labels for calibration."""

import argparse
import hashlib
from pathlib import Path

from app.services.source_evidence import source_text
from research.cpu_distillation.data import read, write
from research.known_item.dataset import frozen_catalog
from research.mobile_context.trial import HEAD, ROOT, sources
from research.source_choices.sheets import key


def make(directory):
    known = {k for k, _, _ in read(ROOT / "source_choices/grades.json")}
    known.update(read(ROOT / "mobile_search/blind-grades.json")["novel"])
    _, _, catalog, _ = frozen_catalog()
    groups = [[] for _ in range(4)]
    mapping = {}
    for idx, (qid, query, guarded, order) in enumerate(sources()[0]):
        if guarded:
            continue
        cards = [(rid, key(qid, rid)) for rid in order[:HEAD]]
        novel = [card for card in cards if card[1] not in known]
        if not novel:
            continue
        repeat = [card for card in cards if card[1] in known][:1]
        masked = []
        for rid, k in novel + repeat:
            token = hashlib.sha256(f"context-blind-1/{k}".encode()).hexdigest()[:12]
            mapping[token] = k
            masked.append({"key": token, "text": source_text(catalog[rid])})
        groups[idx % len(groups)].append(
            {"query": query, "cards": sorted(masked, key=lambda c: c["key"])}
        )
    for i, group in enumerate(groups):
        write(directory / f"cards-{i}.json", group)
    write(directory / "mapping.json", mapping)
    print(f"{len(mapping)} masked cards across {len(groups)} sheets")


def collect(directory, output):
    mapping = read(directory / "mapping.json")
    known = {k: g for k, g, _ in read(ROOT / "source_choices/grades.json")}
    known.update(
        {k: v[0] for k, v in read(ROOT / "mobile_search/blind-grades.json")["novel"].items()}
    )
    novel, repeats, seen = {}, [], set()
    for i in range(4):
        for opaque, grade, reason in read(directory / f"grades-{i}.json"):
            assert (
                opaque in mapping
                and opaque not in seen
                and grade in {"C", "U", "M", "X"}
                and reason.strip()
            )
            seen.add(opaque)
            k = mapping[opaque]
            if k in known:
                repeats.append([k, known[k], grade, reason])
            else:
                novel[k] = [grade, reason]
    assert seen == set(mapping)
    write(output, novel)
    write(output.with_name("masked-repeats.json"), repeats)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=["prepare", "collect"])
    p.add_argument("directory", type=Path)
    p.add_argument("--output", type=Path, default=Path(__file__).with_name("grades.json"))
    args = p.parse_args()
    if args.action == "prepare":
        make(args.directory)
    else:
        collect(args.directory, args.output)
