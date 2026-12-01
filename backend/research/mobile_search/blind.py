"""Make blinded evidence sheets from full-catalog rankings, reusing prior source grades."""

import argparse
import hashlib
from pathlib import Path

import numpy as np

from app.services.semantic import query_status
from app.services.source_evidence import source_text
from research.cpu_distillation.data import read, write
from research.known_item.dataset import frozen_catalog
from research.mobile_search.prepare import DIMENSION, ROOT, cases
from research.source_choices.sheets import key


def host_orders(bundle):
    # This estimates numerical parity; reported handset timings come from Android.
    raw = (bundle / "index.bin").read_bytes()
    count, dim = np.frombuffer(raw, dtype="<u4", count=2)
    assert count == 884 and dim == DIMENSION
    records = np.frombuffer(raw[8:], dtype=[("id", "<u4"), ("v", "<f4", (DIMENSION,))])
    vectors = np.load(bundle / "host-query-vectors.npy", allow_pickle=False)
    ids = records["id"]
    return {
        q: ids[np.lexsort((ids, -score))].tolist()
        for (q, _), score in zip(cases(), vectors @ records["v"].T, strict=True)
    }


def displayed(orders):
    old = read(ROOT / "source_choices/rankings.json.gz")
    eligible = old["eligible"]
    texts = dict(cases())
    result = {}
    for row in old["rows"]:
        q = row["id"]
        order = orders[q]
        assert len(order) == len(eligible) and set(order) == set(eligible)
        # Preserve the existing policy bypass for allergy/restriction and vague requests.
        result[q] = row["ordinary"]["order"] if query_status(texts[q]) else order
    return result


def sheets(orders, directory, prior_extra=()):
    directory.mkdir(parents=True, exist_ok=True)
    reviewed = {k for k, _, _ in read(ROOT / "source_choices/grades.json")}
    covered = reviewed.union(prior_extra)
    _, _, recipes, _ = frozen_catalog()
    texts = dict(cases())
    groups = [[] for _ in range(6)]
    masked = {}
    for idx, (q, ids) in enumerate(displayed(orders).items()):
        novel = [rid for rid in ids[:5] if key(q, rid) not in covered]
        if not novel:
            continue
        # Mix an already-graded card back in. Its former label and system are hidden.
        old = read(ROOT / "source_choices/rankings.json.gz")["rows"][idx]
        repeats = [rid for rid in old["ordinary"]["order"][:5] if rid not in novel]
        items = []
        for rid in novel + repeats[:1]:
            previous_key = key(q, rid)
            opaque = hashlib.sha256(("mobile-blind-v1/" + previous_key).encode()).hexdigest()[:16]
            masked[opaque] = previous_key
            items.append({"key": opaque, "source": source_text(recipes[rid])})
        groups[idx % 6].append({"query": texts[q], "cards": sorted(items, key=lambda x: x["key"])})
    for i, group in enumerate(groups):
        write(directory / f"cards-{i}.json", group)
    write(directory / "mapping.json", masked)
    print("Blind pairs including controls:", len(masked))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    orders = host_orders(args.bundle)
    write(args.bundle / "host-orders.json.gz", orders)
    sheets(orders, args.out)
