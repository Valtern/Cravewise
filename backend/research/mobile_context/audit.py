"""Request a source-only second opinion on partial grades that change paired outcomes."""

import argparse
import hashlib
from pathlib import Path

from app.services.source_evidence import source_text
from research.cpu_distillation.data import read, write
from research.known_item.dataset import frozen_catalog
from research.mobile_context.evaluate import load_grades, tally
from research.mobile_context.trial import HERE, ROOT


def review_sheet(metrics, directory):
    _, _, recipes, _ = frozen_catalog()
    queries = {r["id"]: r["query"] for r in read(ROOT / "source_choices/fresh.json")}
    sheet, mapping = [], {}
    for q, arms in metrics["cases"].items():
        selected = {}
        for base in ("embed", "ordinary", "experimental"):
            a, b = arms["combined"], arms[base]
            for metric, k in (("useful_hit5", 5), ("useful_first", 1)):
                if a["observed"][metric] == b["observed"][metric]:
                    continue
                for arm in (a, b):
                    for rid, key, grade in zip(
                        arm["top5"][:k], arm["keys"][:k], arm["grades"][:k], strict=True
                    ):
                        if grade == "U":
                            selected[key] = (rid, True)
        if not selected:
            continue
        # One control for every affected request hides the decisive cards and their labels.
        for rid, k in zip(arms["embed"]["top5"], arms["embed"]["keys"], strict=True):
            if k not in selected:
                selected[k] = (rid, False)
                break
        cards = []
        for k, (rid, decisive) in selected.items():
            opaque = hashlib.sha256(f"context-independent-1/{k}".encode()).hexdigest()[:12]
            mapping[opaque] = [k, decisive]
            cards.append({"key": opaque, "text": source_text(recipes[rid])})
        sheet.append({"query": queries[q], "cards": sorted(cards, key=lambda x: x["key"])})
    write(directory / "audit-cards.json", sheet)
    write(directory / "audit-map.json", mapping)


def sensitivity(metrics, directory):
    mapping = read(directory / "audit-map.json")
    review = read(directory / "audit-grades.json")
    assert len(review) == len(mapping) and {row[0] for row in review} == set(mapping)
    primary = load_grades(HERE / "grades.json")
    changed = {}
    records = []
    for opaque, grade, reason in review:
        k, decisive = mapping[opaque]
        assert grade in {"C", "U", "M", "X"} and reason.strip()
        records.append([k, decisive, primary[k], grade, reason])
        if decisive and primary[k] == "U" and grade in {"M", "X"}:
            changed[k] = grade
    totals = {}
    for arms in metrics["cases"].values():
        for arm, row in arms.items():
            tally_row = tally([changed.get(k, primary[k]) for k in row["keys"]])["observed"]
            dest = totals.setdefault(arm, {})
            for k in ("useful_first", "useful_hit5", "complete_hit5", "useful_cards"):
                dest[k] = dest.get(k, 0) + tally_row[k]
    return {"cards": records, "discounted_partials": sorted(changed), "sensitivity": totals}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=["prepare", "collect"])
    p.add_argument("metrics", type=Path)
    p.add_argument("directory", type=Path)
    a = p.parse_args()
    if a.action == "prepare":
        review_sheet(read(a.metrics), a.directory)
    else:
        write(HERE / "independent-audit.json", sensitivity(read(a.metrics), a.directory))
