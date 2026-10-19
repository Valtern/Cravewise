"""Bounded representation screen reusing frozen, previously blinded AI labels."""

import argparse
import hashlib
import json
import sys
import time
from collections import Counter
from importlib.metadata import version
from pathlib import Path

import numpy as np
from tokenizers import Tokenizer

from app.services.semantic import Encoder, fingerprint
from research.phase1.snapshot import candidates, load
from research.representation_study.representations import (
    CULINARY,
    fit_all_but_top,
    method_text,
    transform,
    views,
)
from research.semantic_upgrade.experiment import write
from research.semantic_upgrade.legacy import query_status
from research.semantic_upgrade.metrics import evaluate, read

ROOT = Path(__file__).parent
PRIOR = ROOT.parent / "semantic_upgrade"
SNAPSHOT = ROOT.parent / "asian_catalog/catalog_expanded.json.gz"
SYSTEMS = ["minilm_current", "compact", "source_forms", "all_but_top"]


def sha(path):
    raw = (
        path.read_text(encoding="utf-8").encode()
        if path.suffix in {".py", ".md", ".json"}
        else path.read_bytes()
    )
    return hashlib.sha256(raw).hexdigest()


def signatures(model_dir):
    paths = {
        "representations": ROOT / "representations.py",
        "study": ROOT / "study.py",
        "examples": ROOT / "examples.py",
        "protocol": ROOT.parents[2] / "docs/research/representation-study-protocol.md",
        "metrics": PRIOR / "metrics.py",
        "legacy": PRIOR / "legacy.py",
        "development_queries": PRIOR / "queries-development.json",
        "query_manifest": PRIOR / "query-manifest.json",
        "development_judgments": PRIOR / "development-start-judgments.json.gz",
        "start_snapshot": PRIOR / "catalog_start.json.gz",
        "expanded_snapshot": SNAPSHOT,
        "start_vectors": PRIOR / "legacy_vectors.json.gz",
        "expanded_vectors": ROOT.parents[1] / "app/data/semantic_vectors.json.gz",
        "model": model_dir / "model.onnx",
        "tokenizer": model_dir / "tokenizer.json",
    }
    return {
        **{name: sha(path) for name, path in paths.items()},
        "runtime": {
            "python": sys.version,
            **{name: version(name) for name in ("numpy", "onnxruntime", "tokenizers")},
        },
    }


def encode_cached(encoder, texts, cache):
    result = []
    for text in texts:
        key = hashlib.sha256(text.encode()).hexdigest()
        if key not in cache:
            cache[key] = encoder.encode([text])[0].tolist()
        result.append(cache[key])
    return np.asarray(result, dtype=np.float32)


def pearson(x, y):
    if np.std(x) < 1e-9 or np.std(y) < 1e-9:
        return None
    return round(float(np.corrcoef(x, y)[0, 1]), 6)


def precision_bounds(results, labels):
    """Useful P@5 bounds on full rankings without pretending unknowns are zero."""
    keyed = {(row["group"], row["recipe_id"]): row for row in labels["judgments"]}
    grouped = {}
    for query in results:
        for name, ranking in query["rankings"].items():
            rows = [keyed.get((query["group"], rid)) for rid in ranking[:5]]
            useful = sum(
                row is not None
                and row.get("query_grades", {}).get(query["id"], row["grade_0_to_3"]) >= 2
                for row in rows
            )
            unknown = sum(row is None for row in rows)
            grouped.setdefault(query["group"], {}).setdefault(name, []).append(
                (useful / 5, (useful + unknown) / 5)
            )
    return {
        name: dict(
            zip(
                ("lower", "upper"),
                np.mean([np.mean(row[name], axis=0) for row in grouped.values()], axis=0).tolist(),
                strict=True,
            )
        )
        for name in results[0]["rankings"]
    }


def audit(recipes, tokenizer):
    rows = []
    for recipe in recipes:
        texts = views(recipe)
        data = recipe.import_record.data if recipe.import_record else {}
        method = method_text(recipe)
        raw = tokenizer.encode(texts["baseline"])
        culinary = list(CULINARY.finditer(method))
        prefix = texts["baseline"].split("Preparation: ", 1)[0] + "Preparation: "
        lost = sum(
            len(tokenizer.encode(prefix + method[: match.end()]).ids) > 256 for match in culinary
        )
        rows.append(
            {
                "id": recipe.id,
                "source": recipe.import_record.source,
                "tokens": len(raw.ids),
                "truncated": len(raw.ids) > 256,
                "ingredient_count": len(recipe.ingredients),
                "numeric_tokens": sum(token.isdigit() for token in raw.tokens),
                "cuisine": bool(data.get("semantic_metadata", {}).get("cuisines")),
                "native_title": bool(data.get("semantic_metadata", {}).get("native_title")),
                "prep_minutes": recipe.prep_minutes,
                "culinary_mentions": len(culinary),
                "culinary_mentions_after_window": lost,
                "culinary_tail_lost": lost > 0,
                "compact_tokens": len(tokenizer.encode(texts["compact"]).ids),
                "source_forms_tokens": len(tokenizer.encode(texts["source_forms"]).ids),
            }
        )
    summary = {
        "recipes": len(rows),
        "sources": dict(Counter(row["source"] for row in rows)),
        "explicit_cuisine": sum(row["cuisine"] for row in rows),
        "native_title": sum(row["native_title"] for row in rows),
        "known_prep_minutes": sum(row["prep_minutes"] is not None for row in rows),
        "truncated_at_256": sum(row["truncated"] for row in rows),
        "recipes_with_culinary_mentions_lost": sum(row["culinary_tail_lost"] for row in rows),
        "culinary_mentions": sum(row["culinary_mentions"] for row in rows),
        "culinary_mentions_after_window": sum(
            row["culinary_mentions_after_window"] for row in rows
        ),
        "token_quantiles": np.quantile([row["tokens"] for row in rows], [0.5, 0.9, 0.95]).tolist(),
        "compact_truncated": sum(row["compact_tokens"] > 256 for row in rows),
        "source_forms_truncated": sum(row["source_forms_tokens"] > 256 for row in rows),
        "feature_pearson": {
            f"{a}__{b}": pearson([r[a] for r in rows], [r[b] for r in rows])
            for a, b in (
                ("tokens", "ingredient_count"),
                ("tokens", "numeric_tokens"),
                ("tokens", "culinary_mentions_after_window"),
                ("ingredient_count", "culinary_mentions"),
                ("cuisine", "native_title"),
            )
        },
        "limitations": "Mention loss measures verbatim vocabulary positions, not human relevance. "
        "Counts include four unbrowseable records; rankings always use eligible IDs only.",
    }
    return summary, {row["id"]: row for row in rows}


def centered_correlations(results, labels, features):
    keyed = {(row["group"], row["recipe_id"]): row for row in labels["judgments"]}
    values = {key: [] for key in ("tokens", "ingredient_count", "numeric_tokens", "truncated")}
    score_residuals, label_residuals = [], []
    for query in results:
        rows = [row for (g, _), row in keyed.items() if g == query["group"]]
        grades = np.asarray(
            [row.get("query_grades", {}).get(query["id"], row["grade_0_to_3"]) for row in rows]
        )
        label_residuals.extend(grades - grades.mean())
        scores = np.asarray([query["baseline_scores"][row["recipe_id"]] for row in rows])
        score_residuals.extend(scores - scores.mean())
        for key in values:
            column = np.asarray([features[row["recipe_id"]][key] for row in rows], dtype=float)
            values[key].extend(column - column.mean())
    return {
        "method": "Pearson after subtracting each query's judged-pool mean; descriptive only",
        "cosine_vs_grade": pearson(score_residuals, label_residuals),
        "features_vs_grade": {
            key: pearson(column, label_residuals) for key, column in values.items()
        },
        "limitations": "Conditioned on a prior retrieval pool and AI labels; repeated paraphrases, "
        "source/cuisine confounding and nonlinear interactions prevent causal interpretation.",
    }


def run(output, cache_path, model_dir):
    output.mkdir(parents=True, exist_ok=True)
    started = time.perf_counter()
    signature = signatures(model_dir)
    old_cache = read(cache_path) if cache_path.exists() else {}
    cache = old_cache.get("vectors", {}) if old_cache.get("signature") == signature else {}
    encoder = Encoder(model_dir)
    tokenizer = Tokenizer.from_file(str(model_dir / "tokenizer.json"))
    tokenizer.no_truncation()
    tokenizer.no_padding()
    expanded = candidates(load(SNAPSHOT)[0])
    summary, features = audit(expanded, tokenizer)
    write(output / "data-audit.json", {"input_sha256": signature, **summary})
    original = candidates(load(PRIOR / "catalog_start.json.gz")[0])
    recipes = {recipe.id: recipe for recipe in original}
    prior_rankings = read(PRIOR / "development-start-rankings.json.gz")
    # Released guarded queries archive the untouched Phase 1 order in each scope.
    # Reuse that frozen order, rather than a semantic order, for every score tie.
    phase1_orders = {
        query["scope"]: query["rankings"]["minilm_current"]
        for query in prior_rankings["results"]
        if query["current_status"] in {"vague", "restriction_guidance"}
    }
    ids = sorted(
        {rid for query in prior_rankings["results"] for rid in query["rankings"]["minilm_v1_raw"]}
    )
    positions = {rid: index for index, rid in enumerate(ids)}
    documents = {rid: views(recipes[rid]) for rid in ids}
    vectors = read(PRIOR / "legacy_vectors.json.gz")["vectors"]
    baseline = np.asarray(
        [vectors[fingerprint(documents[rid]["baseline"])] for rid in ids], dtype=np.float32
    )
    mean, axis, variance = fit_all_but_top(baseline)
    matrices = {
        "minilm_current": baseline,
        "compact": encode_cached(encoder, [documents[rid]["compact"] for rid in ids], cache),
        "source_forms": encode_cached(
            encoder, [documents[rid]["source_forms"] for rid in ids], cache
        ),
        "all_but_top": transform(baseline, mean, axis),
    }
    labels = read(PRIOR / "development-start-judgments.json.gz")
    judged = {(row["group"], row["recipe_id"]) for row in labels["judgments"]}
    conditional, full, coverage = [], [], {name: [] for name in SYSTEMS}
    correlations = []
    for query in prior_rankings["results"]:
        q = encode_cached(encoder, [query["text"]], cache)[0]
        scores = {
            name: matrix @ (transform([q], mean, axis)[0] if name == "all_but_top" else q)
            for name, matrix in matrices.items()
        }
        # Preserve existing Phase 1 membership and original tie order.
        eligible = phase1_orders[query["scope"]]
        assert set(eligible) == set(query["rankings"]["minilm_v1_raw"])
        ranks = {
            name: sorted(eligible, key=lambda rid: -round(float(scores[name][positions[rid]]), 6))
            for name in SYSTEMS
        }
        for name, ranking in ranks.items():
            assert len(ranking) == len(set(ranking)) == len(eligible)
            assert set(ranking) == set(eligible)
            coverage[name].append(sum((query["group"], rid) in judged for rid in ranking[:5]) / 5)
        pooled = {
            name: [rid for rid in ranking if (query["group"], rid) in judged]
            for name, ranking in ranks.items()
        }
        common = {key: query[key] for key in ("id", "group", "kind", "language", "scope", "text")}
        full.append({**common, "eligible": len(eligible), "rankings": ranks})
        conditional.append({**common, "eligible": len(pooled[SYSTEMS[0]]), "rankings": pooled})
        correlations.append(
            {
                **common,
                "baseline_scores": {
                    rid: float(scores[SYSTEMS[0]][positions[rid]]) for rid in eligible
                },
            }
        )
    report = {"split": "development", "systems": SYSTEMS, "results": conditional}
    metrics = evaluate(report, labels)
    metrics["evidence_class"] = (
        "Previously system-blinded AI labels, conditional judged-pool reranking"
    )
    metrics["evaluation_scope"] = (
        "Original 698 browseable catalog; judged eligible pool per group only"
    )
    metrics["baseline_contract"] = (
        "minilm_current means raw cosine over current evidence-v1 embeddings here; "
        "all systems bypass query guidance equally to isolate representation quality. "
        "Serving still applies its unchanged vague/restriction guards."
    )
    metrics["serving_query_guard_counts"] = dict(
        Counter(query_status(query["text"]) or "ranked" for query in prior_rankings["results"])
    )
    metrics["full_catalog_useful_precision5_bounds"] = precision_bounds(full, labels)
    metrics["full_catalog_top5_judgment_coverage_query_mean"] = {
        name: float(np.mean(values)) for name, values in coverage.items()
    }
    metrics["input_sha256"] = signature
    metrics["baseline_top10_reproduced_queries"] = sum(
        row["rankings"]["minilm_current"][:10] == old["rankings"]["minilm_v1_raw"][:10]
        for row, old in zip(full, prior_rankings["results"], strict=True)
    )
    metrics["pca"] = {
        "fit_documents": len(ids),
        "components_removed": 1,
        "first_component_variance_fraction": float(variance[0]),
        "components_for_90_percent_variance": int(np.searchsorted(variance.cumsum(), 0.9)) + 1,
        "mean_pairwise_cosine": float(
            (np.sum(baseline.sum(axis=0) ** 2) - len(ids)) / (len(ids) * (len(ids) - 1))
        ),
    }
    metrics["correlation_analysis"] = centered_correlations(correlations, labels, features)
    best = max(SYSTEMS[1:], key=lambda name: metrics["macro"][name]["ndcg5"])
    base, winner = metrics["macro"][SYSTEMS[0]], metrics["macro"][best]
    english = metrics["subgroups_query_means"]["language"]["en"]["systems"]
    promising = (
        winner["ndcg5"] - base["ndcg5"] >= 0.03
        and winner["precision5"] - base["precision5"] >= 0.04
        and english[best]["precision5"] >= english[SYSTEMS[0]]["precision5"]
    )
    decision = {
        "policy": "representation-study-selection-v1",
        "input_sha256": signature,
        "chosen_system": best,
        "tuning_complete": True,
        "development_screen_passed": promising,
        "held_out_opened": False,
        "serving_change_authorized_by_evidence": False,
        "reason": "Proceed to a single frozen held-out confirmation"
        if promising
        else (
            "No candidate clears the prespecified development effect-size gate; "
            "keep serving unchanged and held-out sealed"
        ),
    }
    write(cache_path, {"signature": signature, "vectors": cache}, compressed=True)
    write(output / "development-conditional-rankings.json.gz", report, compressed=True)
    write(
        output / "development-full-rankings.json.gz",
        {"split": "development", "systems": SYSTEMS, "results": full},
        compressed=True,
    )
    write(output / "development-metrics.json", metrics)
    decision["development_metrics_sha256"] = sha(output / "development-metrics.json")
    write(output / "selection.json", decision)
    print(
        json.dumps(
            {
                "macro": metrics["macro"],
                "pca": metrics["pca"],
                "coverage": metrics["full_catalog_top5_judgment_coverage_query_mean"],
                "decision": decision["reason"],
                "elapsed_seconds": round(time.perf_counter() - started, 2),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--model-dir", type=Path, default=ROOT.parents[1] / ".semantic-model")
    args = parser.parse_args()
    run(args.output, args.cache, args.model_dir)
