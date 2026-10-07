"""Offline candidate retrieval. Scores never authorize identity or catalog changes.

The frozen JSON contains IDF weights and reviewed source labels, never executable
serialization. This module has no database, HTTP, API-startup or price-sync imports.
"""

import argparse
import hashlib
import json
import math
import re
import statistics
import time
import unicodedata
from collections import Counter
from pathlib import Path

ARTIFACT = Path(__file__).with_name("ingredient_matcher.json")
MANIFEST = Path(__file__).with_name("ingredient_matcher_manifest.json")
VERSION = "unicode-labels-v1"
SOURCES = {"canonical", "recipe", "wikibooks", "taichung", "moa-trade", "moa-rice"}
FORMS = {
    "preparation": {
        "dried": r"\b(?:dried|dry|desiccated)\b|乾",
        "fresh": r"\bfresh\b|鮮",
        "canned": r"\bcanned\b|罐頭",
        "frozen": r"\bfrozen\b|冷凍",
        "cooked": r"\bcooked\b|熟",
        "raw": r"\braw\b|生鮮",
        "pickled": r"\bpickled\b|醃",
        "smoked": r"\bsmoked\b|煙燻",
    },
    "part": {
        "juice": r"\bjuice\b|果汁",
        "zest": r"\b(?:zest|peel)\b|果皮",
        "leaf": r"\b(?:leaf|leaves)\b|葉",
        "seed": r"\b(?:seed|seeds)\b|蓮子",
        "pod": r"\b(?:pod|pods)\b|豆莢|帶殼",
        "kernel": r"\b(?:kernel|kernels|shelled)\b|去殼",
        "root": r"\b(?:root|corm)\b|蓮藕",
        "stem": r"\bstem\b|芋莖",
        "flower": r"\bflower\b|韭菜花",
        "yolk": r"\byolk\b|蛋黃",
        "white": r"\begg white\b|蛋白",
    },
    "acquisition": {
        "breast": r"\bbreast\b|雞胸",
        "thigh": r"\bthigh\b|雞腿",
        "whole": r"\bwhole (?:chicken|fish)\b|肉雞|土雞",
        "fillet": r"\bfillet\b|魚片",
        "ground": r"\b(?:ground|mince|minced)\b|絞肉",
        "paste": r"\bpaste\b|醬",
        "puree": r"\bpuree\b|泥",
        "powder": r"\bpowder\b|粉",
        "extract": r"\b(?:extract|essence)\b",
    },
    "dairy_identity": {
        "milk": r"\bmilk\b|牛奶",
        "cream": r"\bcream\b|鮮奶油",
        "butter": r"\bbutter\b|奶油",
    },
    "fish_identity": {
        "generic": r"\b(?:white fish|fish fillet)\b",
        "salmon": r"\bsalmon\b|鮭魚",
        "tuna": r"\btuna\b|鮪魚",
        "milkfish": r"虱目魚",
        "barramundi": r"金目鱸",
    },
}
DIMENSIONS = {"g": "mass", "kg": "mass", "ml": "volume", "l": "volume", "piece": "count"}


def normalize_label(value: str) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > 512:
        raise ValueError("Label must contain 1-512 characters")
    value = unicodedata.normalize("NFKC", value).casefold()
    normalized = " ".join("".join(c if c.isalnum() else " " for c in value).split())
    if not normalized:
        raise ValueError("Label needs letters or numbers")
    return normalized


def features(value: str, ngrams: tuple[int, int]) -> Counter:
    value = " " + normalize_label(value) + " "
    return Counter(
        value[i : i + n] for n in range(ngrams[0], ngrams[1] + 1) for i in range(len(value) - n + 1)
    )


def vector(value: str, idf: dict, ngrams: tuple[int, int]) -> dict:
    weights = {
        f: (1 + math.log(count)) * idf[f]
        for f, count in features(value, ngrams).items()
        if f in idf
    }
    norm = math.sqrt(sum(v * v for v in weights.values()))
    return {f: v / norm for f, v in weights.items()} if norm else {}


def form_profile(label: str) -> dict:
    label = normalize_label(label)
    return {
        axis: {form for form, pattern in forms.items() if re.search(pattern, label)}
        for axis, forms in FORMS.items()
    }


def blockers(
    label: str, canonical: dict, *, unit: str | None = None, tags: list[str] | None = None
) -> list[str]:
    """Missing form detail cannot justify applying another form's price or identity."""
    observed, target = form_profile(label), form_profile(canonical["name"])
    result = []
    for axis in FORMS:
        if observed[axis] != target[axis] and (observed[axis] or target[axis]):
            result.append(
                axis + ("_mismatch" if observed[axis] and target[axis] else "_unresolved")
            )
    if unit is not None:
        if unit not in DIMENSIONS:
            result.append("unit_unresolved")
        elif DIMENSIONS[unit] != DIMENSIONS[canonical["unit"]]:
            result.append("unit_incompatible_requires_reviewed_conversion")
    if tags is not None and set(tags) != set(canonical["tags"]):
        result.append("restriction_meaning_mismatch")
    return result


class Matcher:
    def __init__(self, artifact: dict):
        if artifact.get("version") != VERSION or artifact.get("algorithm") != "char-tfidf-max":
            raise ValueError("Unsupported ingredient matcher artifact")
        self.artifact = artifact
        self.ngrams = tuple(artifact["ngrams"])
        self.idf = artifact["idf"]
        self.canonical = {i["name"]: i for i in artifact["canonical"]}
        if (
            len(self.canonical) != len(artifact["canonical"])
            or not all(i["unit"] in DIMENSIONS for i in self.canonical.values())
            or not all(
                isinstance(v, (int, float)) and math.isfinite(v) and v > 0
                for v in self.idf.values()
            )
        ):
            raise ValueError("Invalid ingredient matcher schema")
        self.rows = artifact["rows"]
        self.vectors = [vector(r["label"], self.idf, self.ngrams) for r in self.rows]
        self.exact = {}
        for r in self.rows:
            if r["canonical"] not in self.canonical or r["source"] not in SOURCES:
                raise ValueError("Invalid reviewed label")
            self.exact.setdefault((r["source"], normalize_label(r["label"])), set()).add(
                r["canonical"]
            )
        self.rejected = {
            (r["source"], normalize_label(r["label"])): r["reason"] for r in artifact["rejected"]
        }
        self.quarantine = {
            (r["source"], normalize_label(r["label"])): r["reason"] for r in artifact["quarantine"]
        }

    @classmethod
    def load(cls, path: Path = ARTIFACT, manifest: Path = MANIFEST):
        payload = path.read_bytes()
        if len(payload) > 5_000_000:
            raise ValueError("Ingredient artifact exceeds size limit")
        expected = json.loads(manifest.read_text(encoding="utf8"))["artifact_sha256"]
        if hashlib.sha256(payload).hexdigest() != expected:
            raise ValueError("Ingredient artifact integrity check failed")
        return cls(json.loads(payload))

    def rank(
        self,
        label: str,
        source: str = "recipe",
        *,
        limit: int = 5,
        unit: str | None = None,
        tags: list[str] | None = None,
        identity_resolved: bool = True,
        rights_reviewed: bool = True,
    ) -> dict:
        if source not in SOURCES or not 1 <= limit <= 10:
            raise ValueError("Unsupported source or candidate limit")
        normalized = normalize_label(label)
        query = vector(label, self.idf, self.ngrams)
        exact = self.exact.get((source, normalized), set())
        scores, evidence = {}, {}
        for row, weights in zip(self.rows, self.vectors, strict=True):
            name = row["canonical"]
            score = sum(v * weights.get(f, 0) for f, v in query.items())
            if score > scores.get(name, -1):
                scores[name], evidence[name] = score, row
        # Only a source-scoped, single reviewed identity gets exact-lookup priority.
        if len(exact) == 1:
            name = next(iter(exact))
            scores[name] = 1.0
        rejection = self.rejected.get((source, normalized))
        unresolved = self.quarantine.get((source, normalized))
        candidates = []
        for name in sorted(scores, key=lambda n: (n not in exact, -scores[n], n))[:limit]:
            if scores[name] <= 0:
                continue
            reasons = blockers(label, self.canonical[name], unit=unit, tags=tags)
            if len(exact) > 1:
                reasons.append("conflicting_reviewed_identities")
            if rejection:
                reasons.append("explicit_reviewed_rejection")
            if unresolved:
                reasons.append("uncertain_source_identity")
            if not identity_resolved:
                reasons.append("uncertain_source_identity")
            if not rights_reviewed:
                reasons.append("rights_review_required")
            candidates.append(
                {
                    "canonical": name,
                    "score": round(scores[name], 6),
                    "score_kind": "cosine_not_probability",
                    "blockers": reasons,
                    "reviewed_exact": name in exact,
                    "support": evidence[name]
                    | {
                        "evidence": evidence[name]["evidence"][:3],
                        "evidence_count": len(evidence[name]["evidence"]),
                    },
                }
            )
        status = (
            "blocked"
            if rejection or (candidates and all(c["blockers"] for c in candidates))
            else "likely_match"
            if len(exact) == 1
            and any(c["canonical"] in exact and not c["blockers"] for c in candidates)
            else "uncertain"
            if candidates
            else "no_candidate"
        )
        return {
            "label": label,
            "normalized": normalized,
            "source": source,
            "status": status,
            "review_action": "reject_incompatible"
            if rejection
            else "quarantine"
            if status == "blocked"
            else "review_new_identity_or_quarantine"
            if status == "no_candidate"
            else "review_explicit_mapping",
            "rejection_reason": rejection,
            "unresolved_reason": unresolved,
            "candidates": candidates,
            "catalog_mutations": 0,
            "automatic_merge_authorized": False,
            "price_mapping_authorized": False,
            "unit_review": "not_supplied"
            if unit is None
            else "checked_without_invented_conversion",
        }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--label")
    parser.add_argument("--source", choices=sorted(SOURCES), default="recipe")
    parser.add_argument("--unit")
    parser.add_argument("--input", type=Path, help="JSON list of label/source/unit/context objects")
    parser.add_argument("--report", type=Path)
    parser.add_argument("--benchmark", action="store_true")
    args = parser.parse_args()
    if bool(args.label) == bool(args.input):
        parser.error("Supply exactly one --label or --input")
    started = time.perf_counter()
    matcher = Matcher.load()
    load_ms = (time.perf_counter() - started) * 1000
    if args.input:
        if args.input.stat().st_size > 2_000_000:
            parser.error("Audit input exceeds 2 MB")
        rows = json.loads(args.input.read_text(encoding="utf8"))
    else:
        rows = [{"label": args.label, "source": args.source, "unit": args.unit}]
    if not isinstance(rows, list) or not 1 <= len(rows) <= 2000:
        parser.error("Audit input must contain 1-2000 rows")
    output, timings = [], []
    for row in rows:
        started = time.perf_counter()
        output.append(matcher.rank(**row))
        timings.append((time.perf_counter() - started) * 1000)
    report = {
        "mode": "audit_only",
        "catalog_mutations": 0,
        "artifact_sha256": hashlib.sha256(ARTIFACT.read_bytes()).hexdigest(),
        "results": output,
    }
    if args.benchmark:
        report["resources"] = {
            "artifact_bytes": ARTIFACT.stat().st_size,
            "load_ms": round(load_ms, 3),
            "inference_median_ms": round(statistics.median(timings), 3),
            "inference_max_ms": round(max(timings), 3),
        }
        try:
            import resource

            report["resources"]["process_peak_rss_kib"] = resource.getrusage(
                resource.RUSAGE_SELF
            ).ru_maxrss
        except ImportError:
            report["resources"]["process_peak_rss_kib"] = None
    payload = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if args.report:
        args.report.write_text(payload, encoding="utf8")
    else:
        print(payload)


if __name__ == "__main__":
    main()
