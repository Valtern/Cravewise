"""Public-only, offline distillation inputs. Never imported by serving."""

import argparse
import gzip
import hashlib
import json
import re
import unicodedata
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).parent
SEED = 20261022
STRESS = [981, 973, 559, 956, 543, 975, 968, 578]
STYLES = {
    "train": ["short_craving", "preference_sentence", "degree_comparison"],
    "validation": ["menu_question", "ingredient_led", "tradeoff_question"],
    "test": ["meal_scenario", "method_contrast", "mixed_language"],
}
UNLICENSE = {
    "basedcooking": "https://github.com/LukeSmithxyz/based.cooking/blob/"
    "9d4a31a040eedd61e4fb608cb0c114ff9a7c4dd2/LICENSE.md",
    "howtocook": "https://github.com/Anduin2017/HowToCook/blob/"
    "3dfa950f6daf0a5b311fc46619f1b559bac980c4/LICENSE",
}


def digest(value):
    if not isinstance(value, bytes):
        value = json.dumps(value, sort_keys=True, ensure_ascii=False).encode()
    return hashlib.sha256(value).hexdigest()


def read(path):
    path = Path(path)
    raw = path.read_bytes()
    return json.loads(gzip.decompress(raw) if path.suffix == ".gz" else raw)


def write(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = (json.dumps(value, sort_keys=True, ensure_ascii=False, indent=2) + "\n").encode()
    temporary = path.with_name(path.name + ".partial")
    temporary.write_bytes(gzip.compress(raw, mtime=0) if path.suffix == ".gz" else raw)
    temporary.replace(path)


def words(text):
    text = unicodedata.normalize("NFKD", text.casefold())
    return re.findall(r"[^\W_]+", "".join(c for c in text if not unicodedata.combining(c)))


def canonical_title(text):
    text = re.sub(r"\([^)]*\)", "", text)
    return " ".join(w for w in words(text) if w not in {"recipe", "traditional", "style"})


def overlap(a, b):
    return len(a & b) / max(1, len(a | b))


def recipe_groups(documents):
    """Join duplicate/near-duplicate source records before splitting negatives too."""
    ids = sorted(map(int, documents))
    parent = {key: key for key in ids}

    def find(key):
        while parent[key] != key:
            parent[key] = parent[parent[key]]
            key = parent[key]
        return key

    titles = {key: canonical_title(documents[str(key)]["name"]) for key in ids}
    names = {key: set(words(titles[key])) for key in ids}
    shingles = {}
    for key in ids:
        sequence = words(documents[str(key)]["semantic_text"])
        shingles[key] = set(zip(sequence, sequence[1:], sequence[2:], strict=False))
    for i, first in enumerate(ids):
        for second in ids[i + 1 :]:
            same = titles[first] == titles[second]
            near = (
                min(len(names[first]), len(names[second])) >= 2
                and overlap(names[first], names[second]) >= 0.7
            )
            method = overlap(shingles[first], shingles[second]) >= 0.65
            if same or near or method:
                a, b = find(first), find(second)
                parent[max(a, b)] = min(a, b)
    members = {}
    for key in ids:
        members.setdefault(find(key), []).append(key)
    return {key: digest(group)[:16] for group in members.values() for key in group}


def partition(documents, groups):
    stress_groups = {groups[key] for key in STRESS if key in groups}
    split = {}
    for key, group in groups.items():
        bucket = int(digest([SEED, group])[:8], 16) % 10
        split[key] = (
            "test"
            if group in stress_groups or bucket >= 8
            else "validation"
            if bucket == 7
            else "train"
        )
    available = {}
    for key in sorted(groups, key=lambda k: digest([SEED, k])):
        if documents[str(key)]["source"] in UNLICENSE:
            available.setdefault((split[key], groups[key]), key)
    anchors = {}
    for name, count in [("train", 48), ("validation", 8), ("test", 16)]:
        chosen = list(dict.fromkeys(key for key in STRESS if key in split and name == "test"))
        seen = {groups[key] for key in chosen}
        for (kind, group), key in available.items():
            if kind == name and group not in seen and len(chosen) < count:
                chosen.append(key)
                seen.add(group)
        if len(chosen) != count:
            raise ValueError(f"Insufficient disjoint {name} recipe groups")
        anchors[name] = chosen
    return split, anchors


def prepare(directory):
    from app.services.craving_reranker import recipe_evidence
    from app.services.semantic import recipe_text
    from research.human_study.engine import catalog, prepare_search

    if directory.exists() and any(directory.iterdir()):
        raise ValueError("Public preparation requires a fresh directory")
    snapshot, sha, _, by_id = catalog()
    initial = prepare_search({"budget": None, "recipe_scope": "all", "craving": "a rice dish"})
    eligible = initial["baseline_order"]
    imports = {r["recipe"]["id"]: r["import"] for r in snapshot["recipes"]}
    documents = {}
    for rid in eligible:
        recipe, provenance = by_id[rid], imports[rid]
        documents[str(rid)] = {
            "name": recipe.name,
            "evidence": recipe_evidence(recipe),
            "semantic_text": recipe_text(recipe),
            "source": provenance["source"],
            "source_url": provenance["source_url"],
            "source_identity": provenance["external_id"],
            "license": UNLICENSE.get(provenance["source"], "See frozen source attribution"),
            "evidence_sha256": digest(recipe_evidence(recipe).encode()),
        }
    groups = recipe_groups(documents)
    split, anchors = partition(documents, groups)
    for key, row in documents.items():
        row.update(group=groups[int(key)], split=split[int(key)])
    write(directory / "documents.json.gz", documents)
    seeds = []
    for kind, ids in anchors.items():
        for rid in ids:
            seeds.append(
                {
                    "anchor_id": rid,
                    "split": kind,
                    "styles": STYLES[kind],
                    "group": groups[rid],
                    "evidence": documents[str(rid)]["evidence"],
                }
            )
    write(directory / "seeds.json", seeds)
    write(
        directory / "source-freeze.json",
        {
            "seed": SEED,
            "catalog_sha256": sha,
            "eligible_count": len(eligible),
            "documents_sha256": digest((directory / "documents.json.gz").read_bytes()),
            "seeds_sha256": digest(seeds),
            "anchors": anchors,
            "training_sources": UNLICENSE,
            "human_training_examples": 0,
            "group_sizes": dict(Counter(groups.values())),
            "split_candidate_counts": dict(Counter(split.values())),
        },
    )
    print(
        json.dumps({"eligible": len(eligible), "anchors": {k: len(v) for k, v in anchors.items()}})
    )


def validate_queries(pairs, seeds, documents):
    expected = {s["anchor_id"]: s for s in seeds}
    if len(pairs) != len(expected) or {p["anchor_id"] for p in pairs} != set(expected):
        raise ValueError("Missing/duplicate generated seed")
    result = []
    for pair in pairs:
        source = expected[pair["anchor_id"]]
        queries = pair["queries"]
        if len(queries) != 3 or [q["style"] for q in queries] != source["styles"]:
            raise ValueError("Unexpected drafting styles")
        for index, row in enumerate(queries):
            text = row["text"]
            if not isinstance(text, str) or not 8 <= len(text) <= 240:
                raise ValueError("Invalid query length")
            if not row.get("conditions") or not 1 <= len(row["conditions"]) <= 6:
                raise ValueError("Missing source support")
            for condition in row["conditions"]:
                if (
                    not condition.get("claim")
                    or not condition.get("quote")
                    or condition["quote"] not in source["evidence"]
                ):
                    raise ValueError("Unverifiable generated source quote")
            result.append(
                {
                    **row,
                    "id": f"{source['split']}-{source['anchor_id']}-{index}",
                    "anchor_id": source["anchor_id"],
                    "split": source["split"],
                    "group": source["group"],
                    "source_evidence_sha256": documents[str(source["anchor_id"])][
                        "evidence_sha256"
                    ],
                }
            )
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["prepare"])
    parser.add_argument("--directory", type=Path, required=True)
    args = parser.parse_args()
    prepare(args.directory)


if __name__ == "__main__":
    main()
