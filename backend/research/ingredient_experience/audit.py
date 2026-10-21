"""Read-only catalog audit; associations never authorize substitutions or merges."""

import gzip
import hashlib
import itertools
import json
import math
from collections import Counter, defaultdict
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[2]
SNAPSHOT = BACKEND / "research/asian_catalog/catalog_expanded.json.gz"


def load_catalog():
    raw = gzip.decompress(SNAPSHOT.read_bytes())
    return json.loads(raw), hashlib.sha256(raw).hexdigest()


def associations(baskets):
    """Binary recipe incidence. Repeated amounts/lines do not inflate support."""
    frequency, pairs = Counter(), Counter()
    for basket in baskets:
        basket = set(basket)
        frequency.update(basket)
        pairs.update(itertools.combinations(sorted(basket), 2))
    rows = []
    for (a, b), support in pairs.items():
        joint = support / len(baskets)
        rows.append(
            {
                "a": a,
                "b": b,
                "support": support,
                "jaccard": round(support / (frequency[a] + frequency[b] - support), 6),
                "lift": round(support * len(baskets) / (frequency[a] * frequency[b]), 6),
                "npmi": round(
                    math.log(support * len(baskets) / (frequency[a] * frequency[b]))
                    / -math.log(joint),
                    6,
                )
                if joint < 1
                else 0.0,
            }
        )
    return frequency, rows


def audit():
    data, digest = load_catalog()
    names = {r["ingredient"]["id"]: r["ingredient"]["normalized_name"] for r in data["ingredients"]}
    baskets = [
        [names[line["ingredient_id"]] for line in recipe["lines"] if not line["is_optional"]]
        for recipe in data["recipes"]
    ]
    frequency, pairs = associations(baskets)
    normalized = defaultdict(list)
    for name in names.values():
        normalized[name.casefold().strip()].append(name)
    supported = [row for row in pairs if row["support"] >= 5]
    return {
        "policy": "ingredient-experience-audit-v1",
        "snapshot_sha256": digest,
        "ingredients": len(names),
        "recipes": len(baskets),
        "non_ascii_canonical_names": [n for n in names.values() if not n.isascii()],
        "normalized_collisions": [v for v in normalized.values() if len(v) > 1],
        "explicitly_unspecified_names": sum("unspecified" in n for n in names.values()),
        "unused_in_required_recipe_lines": sorted(set(names.values()) - set(frequency)),
        "previous_pages_at_15": math.ceil(len(names) / 15),
        "pair_count": len(pairs),
        "pairs_supported_by_at_least_5_recipes": len(supported),
        "highest_jaccard": sorted(supported, key=lambda r: (-r["jaccard"], r["a"], r["b"]))[:30],
        "highest_npmi": sorted(supported, key=lambda r: (-r["npmi"], r["a"], r["b"]))[:30],
        "frequency": dict(sorted(frequency.items())),
        "limits": (
            "Single frozen curated catalog; source/recipe-family bias, no substitution labels."
        ),
    }


if __name__ == "__main__":
    result = audit()
    Path(__file__).with_name("audit.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    print(json.dumps({k: v for k, v in result.items() if not isinstance(v, (list, dict))}))
