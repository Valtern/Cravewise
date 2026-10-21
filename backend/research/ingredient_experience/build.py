"""Compile presentation/search metadata from retained, reviewed source evidence."""

import gzip
import hashlib
import json
import re
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

from app.data.ingestion.mappings import MEAL_ALIASES, MOA_PRODUCTS, TAICHUNG_PRODUCTS
from research.ingredient_experience.audit import BACKEND, load_catalog

HERE = Path(__file__).parent
NATIVE = re.compile(r"[\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af]")


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write(path, data):
    path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )


def build():
    catalog, digest = load_catalog()
    review = read(HERE / "presentation-review.json")
    category_review = read(HERE / "category-review.json")
    names = {
        r["ingredient"]["id"]: r["ingredient"]["normalized_name"] for r in catalog["ingredients"]
    }
    canonical = set(names.values())
    category_by_name = {}
    for category, members in category_review["groups"].items():
        for name in members:
            if name in category_by_name:
                raise ValueError(f"Repeated browsing assignment: {name}")
            category_by_name[name] = category
    if set(category_by_name) != canonical:
        raise ValueError("Browsing assignments must cover the exact frozen catalog")
    frequency = Counter(
        names[identity]
        for recipe in catalog["recipes"]
        for identity in {
            line["ingredient_id"] for line in recipe["lines"] if not line["is_optional"]
        }
    )
    terms, evidence = defaultdict(set), []

    def add(name, label, source, basis):
        label = " ".join(unicodedata.normalize("NFKC", label).split())
        if (
            name not in canonical
            or not label
            or len(label) > 60
            or label in review["blocked_search_aliases"]
            or (label in canonical and label != name)
        ):
            return
        if label.casefold() == name.casefold():
            return
        terms[name].add(label)
        evidence.append({"canonical": name, "label": label, "source": source, "basis": basis})

    for source, mapping in (
        ("reviewed-recipe-alias", MEAL_ALIASES),
        ("reviewed-moa-price-label", MOA_PRODUCTS),
        ("reviewed-taichung-price-label", TAICHUNG_PRODUCTS),
    ):
        for label, name in sorted(mapping.items()):
            add(name, label, "app/data/ingestion/mappings.py", source)

    asian_path = BACKEND / "app/data/asian_catalog.json.gz"
    asian = json.loads(gzip.decompress(asian_path.read_bytes()))
    display_evidence = []
    for recipe in asian["recipes"]:
        data = recipe["data"]
        for line in data["ingredients"]:
            identity = line["canonical"]
            for label in line.get("identity_review", {}).get("evidence_spans", []):
                if NATIVE.search(label) and not re.search(r"\d|[。;；\n]", label):
                    add(
                        identity,
                        label,
                        data["source_url"],
                        "admitted-source-expression-search-only",
                    )
            if identity in review["display_names"]:
                display_evidence.append(
                    {
                        "canonical": identity,
                        "source_url": data["source_url"],
                        "original": line["original"],
                        "retained_identity_review": line["identity_review"],
                    }
                )
    for row in review["additional_search_terms"]:
        add(row["canonical"], row["label"], row["source"], row["basis"])
    entries = {}
    for name in sorted(canonical):
        entries[name] = {
            "display_name": review["display_names"].get(name, name[0].upper() + name[1:]),
            "category": category_by_name[name],
            "aliases": sorted(terms[name], key=lambda value: (value.casefold(), value)),
            "recipe_count": frequency[name],
            "common_rank": review["common_staples"].index(name)
            if name in review["common_staples"]
            else None,
            "substitution_advice": [review["substitution_advice"][name]]
            if name in review["substitution_advice"]
            else [],
        }
    artifact = {
        "schema": "ingredient-presentation-v1",
        "categories": list(category_review["groups"]),
        "ingredients": entries,
    }
    target = BACKEND / "app/data/ingredient_presentation.json"
    write(target, artifact)
    report = {
        "snapshot_sha256": digest,
        "artifact_sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
        "input_sha256": {
            str(path.relative_to(BACKEND)): hashlib.sha256(
                path.read_bytes()
                if path.suffix == ".gz"
                else path.read_text(encoding="utf-8").encode()
            ).hexdigest()
            for path in [
                asian_path,
                HERE / "presentation-review.json",
                HERE / "category-review.json",
            ]
        },
        "reviewed_mapping_sha256": hashlib.sha256(
            json.dumps(
                [MEAL_ALIASES, MOA_PRODUCTS, TAICHUNG_PRODUCTS], sort_keys=True, ensure_ascii=False
            ).encode()
        ).hexdigest(),
        "canonical_count": len(canonical),
        "display_name_edits": len(review["display_names"]),
        "search_terms": sum(len(value) for value in terms.values()),
        "ingredients_with_search_terms": len([value for value in terms.values() if value]),
        "native_search_terms": sum(
            bool(NATIVE.search(v)) for values in terms.values() for v in values
        ),
        "category_counts": dict(Counter(category_by_name.values())),
        "aliases": sorted(
            evidence, key=lambda row: (row["canonical"], row["label"], row["source"])
        ),
        "display_evidence": display_evidence,
        "semantics": review["semantics"],
    }
    write(HERE / "transformation.json", report)
    return report


if __name__ == "__main__":
    result = build()
    print(json.dumps({k: v for k, v in result.items() if not isinstance(v, (dict, list))}))
