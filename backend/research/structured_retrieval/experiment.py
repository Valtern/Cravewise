"""Development-only comparison of flat versus relational culinary evidence."""

import argparse
import hashlib
import json
import sys
from collections import Counter, defaultdict
from importlib.metadata import version
from pathlib import Path

import numpy as np

from app.services.semantic import Encoder, fingerprint
from research.phase1.snapshot import candidates, load
from research.representation_study.study import precision_bounds
from research.semantic_upgrade.experiment import write
from research.semantic_upgrade.metrics import evaluate, read
from research.structured_retrieval.culinary import (
    decompose,
    extract,
    facet_score,
    flat_facts,
    serialized,
)

ROOT = Path(__file__).parent
PRIOR = ROOT.parent / "semantic_upgrade"
APP = ROOT.parents[1] / "app"
SYSTEMS = ["minilm_current", "flat_attributes", "relational_attributes"]
WEIGHT = 0.20


def digest(path):
    raw = (
        path.read_text(encoding="utf-8").encode()
        if path.suffix in {".py", ".md", ".json"}
        else path.read_bytes()
    )
    return hashlib.sha256(raw).hexdigest()


def signature(model_dir):
    paths = {
        "extractor": ROOT / "culinary.py",
        "experiment": ROOT / "experiment.py",
        "examples": ROOT / "examples.py",
        "protocol": ROOT.parents[2] / "docs/research/structured-retrieval-protocol.md",
        "snapshot": PRIOR / "catalog_start.json.gz",
        "expanded_snapshot": ROOT.parent / "asian_catalog/catalog_expanded.json.gz",
        "legacy_vectors": PRIOR / "legacy_vectors.json.gz",
        "expanded_vectors": APP / "data/semantic_vectors.json.gz",
        "prior_rankings": PRIOR / "development-start-rankings.json.gz",
        "judgments": PRIOR / "development-start-judgments.json.gz",
        "queries": PRIOR / "queries-development.json",
        "manifest": PRIOR / "query-manifest.json",
        "metrics": PRIOR / "metrics.py",
        "legacy": PRIOR / "legacy.py",
        "bounds": ROOT.parent / "representation_study/study.py",
        "hydrator": ROOT.parent / "phase1/snapshot.py",
        "method_text": ROOT.parent / "representation_study/representations.py",
        "model": model_dir / "model.onnx",
        "tokenizer": model_dir / "tokenizer.json",
    }
    return {
        "files": {key: digest(path) for key, path in paths.items()},
        "application": {
            path.relative_to(APP).as_posix(): digest(path) for path in sorted(APP.rglob("*.py"))
        },
        "runtime": {
            "python": sys.version,
            **{name: version(name) for name in ("numpy", "onnxruntime", "tokenizers")},
        },
        "ranker_weight": WEIGHT,
    }


def audit(recipes, facts):
    dimensions, roles, sources = Counter(), Counter(), defaultdict(Counter)
    failures, rows = [], []
    for recipe in recipes:
        record = facts[recipe.id]
        data = recipe.import_record.data if recipe.import_record else {}
        authorized = [
            recipe.name,
            recipe.instructions,
            str(recipe.prep_minutes),
            *[line.ingredient.normalized_name for line in recipe.ingredients],
            *data.get("semantic_metadata", {}).get("cuisines", []),
        ]
        for fact in record:
            if not any(fact.evidence in text for text in authorized):
                failures.append({"id": recipe.id, "fact": serialized([fact])[0]})
        observed = {
            fact.dimension
            for fact in record
            if fact.role not in {"unknown", "intermediate", "storage", "preparation", "garnish"}
        }
        dimensions.update(observed)
        roles.update(fact.role for fact in record)
        sources[recipe.import_record.source].update(observed)
        rows.append({"recipe_id": recipe.id, "facts": serialized(record)})
    if failures:
        raise ValueError(f"Ungrounded spans: {failures[:2]}")
    return {
        "recipes": len(recipes),
        "facts": sum(map(len, facts.values())),
        "recipes_by_dimension": dict(dimensions),
        "fact_roles": dict(roles),
        "publisher_dimension_counts": dict(sources),
        "unmatched_verbatim_spans": len(failures),
        "limits": (
            "Verbatim-span validation proves provenance, not patient/role correctness. "
            "Dimension coverage counts some ingredient properties; "
            "it is not dish-level extraction recall."
        ),
    }, rows


def run(output, model_dir):
    output.mkdir(parents=True, exist_ok=True)
    inputs = signature(model_dir)
    encoder = Encoder(model_dir)
    original = {
        recipe.id: recipe for recipe in candidates(load(PRIOR / "catalog_start.json.gz")[0])
    }
    expanded = candidates(load(ROOT.parent / "asian_catalog/catalog_expanded.json.gz")[0])
    facts = {recipe.id: extract(recipe) for recipe in expanded}
    flattened = {recipe.id: flat_facts(recipe) for recipe in expanded}
    summary, fact_rows = audit(expanded, facts)
    write(
        output / "catalog-facts.json.gz",
        {"signature": inputs, "recipes": fact_rows},
        compressed=True,
    )
    write(output / "catalog-audit.json", {"signature": inputs, **summary})
    prior = read(PRIOR / "development-start-rankings.json.gz")
    orders = {
        query["scope"]: query["rankings"]["minilm_current"]
        for query in prior["results"]
        if query["current_status"] in {"vague", "restriction_guidance"}
    }
    ids = sorted({rid for values in orders.values() for rid in values})
    positions = {rid: i for i, rid in enumerate(ids)}
    from research.semantic_upgrade.legacy import recipe_text

    index = read(PRIOR / "legacy_vectors.json.gz")["vectors"]
    matrix = np.asarray(
        [index[fingerprint(recipe_text(original[rid]))] for rid in ids], dtype=np.float32
    )
    labels = read(PRIOR / "development-start-judgments.json.gz")
    judged = {(row["group"], row["recipe_id"]): row for row in labels["judgments"]}
    conditional, full, facets_report = [], [], []
    diagnostics = defaultdict(lambda: defaultdict(list))
    for query in prior["results"]:
        facets = decompose(query["text"])
        dense = matrix @ encoder.encode([query["text"]])[0]
        eligible = orders[query["scope"]]
        scores = {"minilm_current": {rid: float(dense[positions[rid]]) for rid in eligible}}
        states = {}
        for name, collection, relational in (
            ("flat_attributes", flattened, False),
            ("relational_attributes", facts, True),
        ):
            evidence = {
                rid: facet_score(facets, collection[rid], relational=relational) for rid in eligible
            }
            scores[name] = {
                rid: float(dense[positions[rid]]) + WEIGHT * evidence[rid][0] for rid in eligible
            }
            states[name] = {rid: evidence[rid][1] for rid in eligible}
        ranks = {
            name: sorted(eligible, key=lambda rid: -round(values[rid], 6))
            for name, values in scores.items()
        }
        assert all(
            set(rank) == set(eligible) and len(rank) == len(eligible) for rank in ranks.values()
        )
        common = {key: query[key] for key in ("id", "group", "kind", "language", "scope", "text")}
        full.append({**common, "eligible": len(eligible), "rankings": ranks})
        pooled = {
            name: [rid for rid in rank if (query["group"], rid) in judged]
            for name, rank in ranks.items()
        }
        conditional.append(
            {**common, "eligible": len(pooled["minilm_current"]), "rankings": pooled}
        )
        for name in states:
            for rid in pooled[name][:5]:
                values = states[name][rid]
                complete = bool(values) and all(value == 1 for value in values)
                row = judged[query["group"], rid]
                grade = row.get("query_grades", {}).get(query["id"], row["grade_0_to_3"])
                diagnostics[name]["all_recognized_facets_supported"].append(complete)
                diagnostics[name]["facet_unknown_fraction"].append(
                    sum(value == 0 for value in values) / len(values) if values else 1
                )
                if complete:
                    diagnostics[name]["complete_but_grade_below_3"].append(grade < 3)
        facets_report.append(
            {
                **common,
                "facets": serialized(facets),
                "top5_states": {
                    name: [
                        {"recipe_id": rid, "states": states[name][rid]} for rid in ranks[name][:5]
                    ]
                    for name in states
                },
            }
        )
    metrics = evaluate({"split": "development", "systems": SYSTEMS, "results": conditional}, labels)
    metrics.update(
        {
            "signature": inputs,
            "scope": (
                "Conditional reranking of previously judged eligible pool; original 698 catalog"
            ),
            "baseline_contract": (
                "Raw cosine for every system; serving guards unchanged "
                "and bypassed equally for this comparison"
            ),
            "full_catalog_useful_precision5_bounds": precision_bounds(full, labels),
            "facet_diagnostics_query_mean": {
                name: {
                    key: float(np.mean(values)) if values else None
                    for key, values in fields.items()
                }
                for name, fields in diagnostics.items()
            },
            "queries_with_no_recognized_facets": sum(not row["facets"] for row in facets_report),
            "recognized_facets": sum(len(row["facets"]) for row in facets_report),
            "facet_diagnostic_limit": (
                "Computed from the extractor itself, not independent relevance. "
                "All parsed facets matching does not mean the complete craving matches. "
                "Grade3 comparison reuses prior AI labels."
            ),
            "baseline_top10_reproduced_queries": sum(
                row["rankings"]["minilm_current"][:10] == old["rankings"]["minilm_v1_raw"][:10]
                for row, old in zip(full, prior["results"], strict=True)
            ),
        }
    )
    baseline, flat, relation = (metrics["macro"][name] for name in SYSTEMS)
    english = metrics["subgroups_query_means"]["language"]["en"]["systems"]
    promising = (
        relation["ndcg5"] - baseline["ndcg5"] >= 0.03
        and relation["precision5"] - baseline["precision5"] >= 0.04
        and english["relational_attributes"]["precision5"]
        >= english["minilm_current"]["precision5"]
        and relation["ndcg5"] > flat["ndcg5"]
    )
    write(output / "development-metrics.json", metrics)
    write(
        output / "development-rankings.json.gz",
        {"split": "development", "systems": SYSTEMS, "results": full},
        compressed=True,
    )
    write(
        output / "development-conditional-rankings.json.gz",
        {"split": "development", "systems": SYSTEMS, "results": conditional},
        compressed=True,
    )
    write(output / "development-facets.json", facets_report)
    write(
        output / "selection.json",
        {
            "policy": "structured-retrieval-v1",
            "signature": inputs,
            "development_metrics_sha256": digest(output / "development-metrics.json"),
            "chosen_system": "relational_attributes",
            "tuning_complete": True,
            "development_gate_passed": promising,
            "held_out_opened": False,
            "deploy": False,
            "decision": "Freeze for held-out confirmation"
            if promising
            else "Reject promotion; preserve held-out and serving",
        },
    )
    print(
        json.dumps(
            {
                "macro": metrics["macro"],
                "gate_passed": promising,
                "diagnostics": metrics["facet_diagnostics_query_mean"],
                "empty_queries": metrics["queries_with_no_recognized_facets"],
                "facts": summary["facts"],
                "dimension_coverage": summary["recipes_by_dimension"],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT)
    parser.add_argument("--model-dir", type=Path, default=ROOT.parents[1] / ".semantic-model")
    args = parser.parse_args()
    run(args.output, args.model_dir)
