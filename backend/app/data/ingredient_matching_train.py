"""Reproducible local CPU fitting/evaluation of the audit-only TF-IDF retriever.

No external downloads, database connections, stochastic training, or sklearn are
needed. Only accepted reviewed positives fit IDF. Quarantine is never a negative.
"""

import argparse
import hashlib
import json
import math
import platform
import time
from collections import Counter, defaultdict
from datetime import UTC, datetime
from difflib import SequenceMatcher
from pathlib import Path

from app.data.ingestion.mappings import (
    CANONICAL,
    MEAL_ALIASES,
    MOA_PRODUCTS,
    REAL_CATALOG,
    REJECTED_PRICE_PRODUCTS,
    REVIEWED_INGREDIENTS,
    REVIEWED_RECIPES,
    RICE_PRODUCTS,
    TAICHUNG_PRODUCTS,
)
from app.data.ingredient_matching import (
    ARTIFACT,
    MANIFEST,
    VERSION,
    Matcher,
    features,
    normalize_label,
)
from app.data.seed_catalog import load_catalog

ROOT = Path(__file__).parent
INPUTS = [
    "fixtures/ingredients.json",
    "reviewed_ingredients.json",
    "reviewed_recipes.json",
    "real_catalog.json",
    "real_catalog_audit.json",
    "ingestion/mappings.py",
    "ingredient_matching.py",
    "ingredient_matching_train.py",
    "ingredient_matching_decisions.json",
]
SEED = "cravewise-ingredient-groups-v1"


def digest(path: Path) -> str:
    # Git/Windows may check source files out with CRLF. Source provenance uses
    # normalized UTF-8/LF; the frozen artifact checksum still covers exact bytes.
    return hashlib.sha256(path.read_text(encoding="utf8").encode("utf8")).hexdigest()


def reviewed_data() -> dict:
    names = {i.name for i in load_catalog().ingredients}
    for rows in [
        REVIEWED_INGREDIENTS,
        REVIEWED_RECIPES["new_ingredients"],
        REAL_CATALOG["new_ingredients"],
    ]:
        names.update(i["name"] for i in rows)
    canonical = [
        {"name": n, "unit": CANONICAL[n]["unit"], "tags": CANONICAL[n]["tags"]}
        for n in sorted(names)
    ]
    decisions = json.loads((ROOT / "ingredient_matching_decisions.json").read_text(encoding="utf8"))
    quarantine = decisions["preprocessing_quarantine"]
    quarantine_keys = {(r["source"], normalize_label(r["label"])) for r in quarantine}
    reviewed_aliases = {r["label"]: r for r in decisions["accepted_recipe_aliases"]}
    rows, conflicts = [], []

    def add(label, name, source, evidence):
        if (source, normalize_label(label)) in quarantine_keys:
            return
        if name in names:
            if normalize_label(label) in names and normalize_label(label) != name:
                conflicts.append(
                    {
                        "label": label,
                        "canonical": name,
                        "source": source,
                        "reason": "Alias equals another promoted canonical identity",
                        "evidence": evidence,
                    }
                )
            else:
                rows.append(
                    {"label": label, "canonical": name, "source": source, "evidence": evidence}
                )

    for name in sorted(names):
        add(name, name, "canonical", "promoted vocabulary; pinned input digests")
    for label, name in sorted(MEAL_ALIASES.items()):
        if label != name:
            if label in reviewed_aliases:
                for link in reviewed_aliases[label]["evidence"]:
                    add(label, name, "recipe", link)
            else:
                add(
                    label,
                    name,
                    "recipe",
                    "ingestion/mappings.py#MEAL_ALIASES; reviewed identity only",
                )
    for source, mapping in [("taichung", TAICHUNG_PRODUCTS), ("moa-trade", MOA_PRODUCTS)]:
        for label, name in sorted(mapping.items()):
            add(label, name, source, "ingestion/mappings.py + reviewed source_alias_decisions")
    for field, (name, label, *_rest) in sorted(RICE_PRODUCTS.items()):
        add(label, name, "moa-rice", "MOA dataset 17092 reviewed field " + field)
    for recipe in REAL_CATALOG["recipes"]:
        for item in recipe["data"]["ingredients"]:
            add(item["original"], item["canonical"], "wikibooks", recipe["data"]["revision_url"])
    # Collapse repeated surface forms, retaining all revision evidence.
    grouped = {}
    for row in rows:
        key = (row["source"], normalize_label(row["label"]), row["canonical"])
        if key in grouped:
            grouped[key]["evidence"] = sorted(set(grouped[key]["evidence"] + [row["evidence"]]))
        else:
            grouped[key] = row | {"evidence": [row["evidence"]]}
    rows = sorted(grouped.values(), key=lambda r: (r["source"], r["label"], r["canonical"]))
    rejected = [
        {"source": source, "label": label, "reason": reason}
        for source, mapping in sorted(REJECTED_PRICE_PRODUCTS.items())
        for label, reason in sorted(mapping.items())
    ]
    audit = json.loads((ROOT / "real_catalog_audit.json").read_text(encoding="utf8"))
    rejected_keys = {(r["source"], r["label"]) for r in rejected}
    unresolved = [
        r
        for r in audit["source_alias_decisions"]
        if r["decision"] != "accepted" and (r["source"], r["label"]) not in rejected_keys
    ]
    return {
        "canonical": canonical,
        "rows": rows,
        "rejected": rejected,
        "conflicts": conflicts,
        "unresolved": unresolved,
        "quarantine": quarantine,
    }


def fit(canonical: list, rows: list, rejected: list, ngrams: tuple[int, int]) -> dict:
    frequency = Counter(f for row in rows for f in features(row["label"], ngrams))
    return {
        "version": VERSION,
        "algorithm": "char-tfidf-max",
        "ngrams": list(ngrams),
        "idf": {
            f: round(1 + math.log((1 + len(rows)) / (1 + count)), 10)
            for f, count in sorted(frequency.items())
        },
        "canonical": canonical,
        "rows": rows,
        "rejected": rejected,
        "quarantine": json.loads(
            (ROOT / "ingredient_matching_decisions.json").read_text(encoding="utf8")
        )["preprocessing_quarantine"],
    }


def metrics(queries: list, ranks: list) -> dict:
    n = len(queries)
    return {
        "n": n,
        "top1_correct": sum(
            r[0] == q["canonical"] for q, r in zip(queries, ranks, strict=True) if r
        ),
        "top5_correct": sum(q["canonical"] in r[:5] for q, r in zip(queries, ranks, strict=True)),
        "top1_accuracy": round(
            sum(bool(r) and r[0] == q["canonical"] for q, r in zip(queries, ranks, strict=True))
            / n,
            6,
        )
        if n
        else None,
        "top5_recall": round(
            sum(q["canonical"] in r[:5] for q, r in zip(queries, ranks, strict=True)) / n, 6
        )
        if n
        else None,
    }


def evaluate(data: dict, train: list, queries: list, ngrams: tuple[int, int]) -> dict:
    model = Matcher(fit(data["canonical"], train, data["rejected"], ngrams))
    ranks = [
        [c["canonical"] for c in model.rank(q["label"], q["source"])["candidates"]] for q in queries
    ]
    report = metrics(queries, ranks)
    report["chinese"] = metrics(
        [q for q in queries if contains_chinese(q["label"])],
        [r for q, r in zip(queries, ranks, strict=True) if contains_chinese(q["label"])],
    )
    report["english"] = metrics(
        [q for q in queries if not contains_chinese(q["label"])],
        [r for q, r in zip(queries, ranks, strict=True) if not contains_chinese(q["label"])],
    )
    report["failures"] = [
        {"query": q, "ranked": r}
        for q, r in zip(queries, ranks, strict=True)
        if not r or r[0] != q["canonical"]
    ]
    return report


def contains_chinese(label: str) -> bool:
    return any("\u3400" <= c <= "\u9fff" for c in label)


def baseline(data: dict, train: list, queries: list, method: str) -> dict:
    ranks = []
    exact = defaultdict(set)
    for row in train:
        exact[(row["source"], normalize_label(row["label"]))].add(row["canonical"])
    for q in queries:
        if method == "exact":
            ranked = sorted(exact[(q["source"], normalize_label(q["label"]))])
        else:
            scores = defaultdict(float)
            for row in train:
                score = SequenceMatcher(
                    None, normalize_label(q["label"]), normalize_label(row["label"]), autojunk=False
                ).ratio()
                scores[row["canonical"]] = max(scores[row["canonical"]], score)
            ranked = sorted(scores, key=lambda n: (-scores[n], n))[:5]
        ranks.append(ranked)
    return metrics(queries, ranks) | {
        "chinese": metrics(
            [q for q in queries if contains_chinese(q["label"])],
            [r for q, r in zip(queries, ranks, strict=True) if contains_chinese(q["label"])],
        )
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument(
        "--freeze", action="store_true", help="Write artifact and integrity manifest"
    )
    args = parser.parse_args()
    started = time.perf_counter()
    data = reviewed_data()
    # Sort independent identities by a seeded hash. All aliases/recipes/languages of
    # held-out identities are excluded. Public canonical names remain the candidate
    # index, just as unseen documents require a known destination vocabulary.
    groups = sorted(
        (i["name"] for i in data["canonical"]),
        key=lambda n: hashlib.sha256((SEED + n).encode()).hexdigest(),
    )
    val_groups, test_groups = set(groups[:53]), set(groups[53:106])
    train_groups = set(groups[106:])
    train = [
        r for r in data["rows"] if r["source"] == "canonical" or r["canonical"] in train_groups
    ]
    val = [r for r in data["rows"] if r["source"] != "canonical" and r["canonical"] in val_groups]
    test = [r for r in data["rows"] if r["source"] != "canonical" and r["canonical"] in test_groups]
    validation = {str(ng): evaluate(data, train, val, ng) for ng in [(1, 3), (2, 4), (3, 5)]}
    selected = max(
        validation, key=lambda n: (validation[n]["top5_recall"], validation[n]["top1_accuracy"], n)
    )
    ng = tuple(json.loads(selected.replace("(", "[").replace(")", "]")))
    test_reports = {
        "exact_source_alias": baseline(data, train, test, "exact"),
        "sequence_similarity": baseline(data, train, test, "sequence"),
        "selected_char_tfidf": evaluate(data, train, test, ng),
    }
    # Independent source transfer: no Taichung aliases fit/indexed, including
    # surface variants; MOA-reviewed Chinese aliases may supply lexical evidence.
    cross_train = [r for r in data["rows"] if r["source"] != "taichung"]
    cross_queries = [r for r in data["rows"] if r["source"] == "taichung"]
    cross = {
        "exact_source_alias": baseline(data, cross_train, cross_queries, "exact"),
        "sequence_similarity": baseline(data, cross_train, cross_queries, "sequence"),
        "selected_char_tfidf": evaluate(data, cross_train, cross_queries, ng),
    }
    full = fit(data["canonical"], data["rows"], data["rejected"], ng)
    model = Matcher(full)
    seen = [r for r in data["rows"] if r["source"] != "canonical"]
    known = metrics(
        seen,
        [[c["canonical"] for c in model.rank(r["label"], r["source"])["candidates"]] for r in seen],
    )
    rejection_results = [model.rank(r["label"], r["source"]) for r in data["rejected"]]
    audit_rows = []
    for c in data["canonical"]:
        result = model.rank(c["name"], "canonical", limit=5)
        neighbors = [i for i in result["candidates"] if i["canonical"] != c["name"]][:3]
        audit_rows.append(
            {
                "canonical": c["name"],
                "neighbors": neighbors,
                "decision": "preserve_identity_pending_independent_review",
            }
        )
    payload = (
        json.dumps(full, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n"
    ).encode()
    report = {
        "version": VERSION,
        "input_sha256": {p: digest(ROOT / p) for p in INPUTS},
        "seed": SEED,
        "algorithm": "char-tfidf-max",
        "selected_ngrams": ng,
        "composition": {
            "canonical": len(data["canonical"]),
            "positive_rows": len(data["rows"]),
            "positive_by_source": dict(Counter(r["source"] for r in data["rows"])),
            "explicit_rejected_price_labels": len(data["rejected"]),
            "unresolved_price_labels_not_negatives": len(data["unresolved"]),
            "conflicting_aliases_not_training_labels": len(data["conflicts"]),
        },
        "split": {
            "train_identities": sorted(train_groups),
            "validation_identities": sorted(val_groups),
            "test_identities": sorted(test_groups),
            "train_rows": len(train),
            "validation_rows": len(val),
            "test_rows": len(test),
            "public_canonical_names_in_index": True,
            "all_held_out_identity_aliases_excluded": True,
        },
        "validation_experiments": validation,
        "held_out_test": test_reports,
        "taichung_source_holdout": cross,
        "known_alias_sanity_not_generalization": known,
        "negative_safety": {
            "n": len(rejection_results),
            "blocked": sum(r["status"] == "blocked" for r in rejection_results),
            "automatic_merges": 0,
        },
        "conflicts": data["conflicts"],
        "canonical_audit": audit_rows,
        "artifact_bytes": len(payload),
        "artifact_sha256": hashlib.sha256(payload).hexdigest(),
        "environment": {
            "python": platform.python_version(),
            "platform": platform.platform(),
            "training_dependencies": "Python standard library",
            "compute": "CPU",
        },
        "training_seconds": round(time.perf_counter() - started, 3),
        "generated_at": datetime.now(UTC).isoformat(),
    }
    args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    if args.freeze:
        ARTIFACT.write_bytes(payload)
        manifest = {
            k: report[k]
            for k in [
                "version",
                "algorithm",
                "selected_ngrams",
                "input_sha256",
                "seed",
                "artifact_bytes",
                "artifact_sha256",
                "environment",
                "training_seconds",
                "generated_at",
            ]
        }
        manifest["licenses"] = {
            "review_decisions": "CraveWise project-owned curation",
            "recipe_labels": "CC BY-SA 4.0; revision URLs retained in each row",
            "official_labels": "Taiwan Government Open Data License 1.0",
            "artifact": "CC BY-SA 4.0; attribution in rows and provenance document",
            "external_dataset_rows_in_artifact": 0,
            "independently_reviewed_external_synonyms": 2,
            "external_synonym_attribution": "FoodOn contributors, snapshot cd735402; "
            "Wikibooks contributors, Cookbook:Green Onion revision 4520553",
        }
        manifest["role"] = "audit/review assistance; no database mutation or customer inference"
        MANIFEST.write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
        )
    print(
        json.dumps(
            {
                k: report[k]
                for k in [
                    "composition",
                    "selected_ngrams",
                    "artifact_bytes",
                    "artifact_sha256",
                    "training_seconds",
                ]
            }
        )
    )
    print(
        json.dumps(
            {
                "held_out_test": {
                    k: {m: v[m] for m in ["n", "top1_accuracy", "top5_recall", "chinese"]}
                    for k, v in test_reports.items()
                },
                "taichung_source_holdout": {
                    k: {m: v[m] for m in ["n", "top1_accuracy", "top5_recall"]}
                    for k, v in cross.items()
                },
            }
        )
    )


if __name__ == "__main__":
    main()
