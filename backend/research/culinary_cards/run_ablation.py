"""Run the frozen public-food diagnostic offline; GPU is an explicit separate command."""

import argparse
import gzip
import hashlib
import json
import os
import random
import time
from collections import Counter
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np

from research.culinary_cards.compiler import catalog_sources, digest

ROOT = Path(__file__).resolve().parent
BACKEND = ROOT.parents[1]
COHORT = ROOT / "cohort-908.json"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read(path):
    raw = Path(path).read_bytes()
    return json.loads(gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw)


def write(path, value):
    path = Path(path)
    raw = (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()
    data = gzip.compress(raw, mtime=0) if path.suffix == ".gz" else raw
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_bytes(data)
    temporary.replace(path)


def validate_order(eligible, ranking):
    if (
        len(set(eligible)) != len(eligible)
        or len(ranking) != len(eligible)
        or set(ranking) != set(eligible)
    ):
        raise ValueError("Ranking changed eligible membership")


def target_summary(rows, arm):
    rows = [row for row in rows if row.get("target_id") is not None]
    return {
        "requests": len(rows),
        "target_eligible": sum(row["target_id"] in row["eligible"] for row in rows),
        "target_at_1": sum(row["target_id"] in row["rankings"].get(arm, [])[:1] for row in rows),
        "target_at_5": sum(row["target_id"] in row["rankings"].get(arm, [])[:5] for row in rows),
    }


def grade_bounds(grades, accepted):
    lower = int(any(grade in accepted for grade in grades))
    upper = int(bool(lower or any(grade is None or grade == "X" for grade in grades)))
    return [lower, upper]


def prior_proxy(args):
    from app.services.source_evidence import source_text
    from research.phase1.snapshot import candidates, load
    from research.source_choices.sheets import key

    data = read(args.baseline)
    old_snapshot, old_sha = load(args.old_snapshot)
    new_snapshot, new_sha = load(args.snapshot)
    archived = read(BACKEND / "research/source_choices/rankings.json.gz")
    if (
        old_sha != archived["snapshot_sha256"]
        or new_sha != data["provenance"]["snapshot_sha256_uncompressed"]
    ):
        raise ValueError("Proxy snapshot provenance mismatch")
    old = {r.id: source_text(r) for r in candidates(old_snapshot)}
    new = {r.id: source_text(r) for r in candidates(new_snapshot)}
    cases_path = BACKEND / "research/source_choices/fresh.json"
    grades_path = BACKEND / "research/source_choices/grades.json"
    cases = {case["id"]: case["query"] for case in read(cases_path)}
    grades = {k: g for k, g, _ in read(grades_path)}
    rows = [row for row in data["results"] if "prior" in row["slices"]]
    arm = getattr(args, "arm", "arm0")
    if any(arm not in row["rankings"] for row in rows):
        raise ValueError(f"Prior proxy requires every ranking from {arm}")
    counts = {"complete_at_5": [0, 0], "useful_at_1": [0, 0], "useful_at_5": [0, 0]}
    matched = unknown = 0
    for row in rows:
        case_id = row["id"].removeprefix("prior-")
        if cases.get(case_id) != row["text"] or row["constraints"] != {
            "budget": None,
            "recipe_scope": "all",
        }:
            raise ValueError("Prior proxy query or constraints changed")
        observed = []
        for rid in row["rankings"][arm][:5]:
            grade = (
                grades.get(key(case_id, rid))
                if old.get(rid) == new.get(rid) and rid in old
                else None
            )
            matched += grade is not None
            unknown += grade is None or grade == "X"
            observed.append(grade)
        for metric, values, accepted in (
            ("complete_at_5", observed, {"C"}),
            ("useful_at_1", observed[:1], {"C", "U"}),
            ("useful_at_5", observed, {"C", "U"}),
        ):
            low, high = grade_bounds(values, accepted)
            counts[metric][0] += low
            counts[metric][1] += high
    output = {
        "evidence_class": (
            "consumed historical AI source grades; diagnostic proxy only, not human ratings"
        ),
        "queries": len(rows),
        "arm": arm,
        "top5_positions": sum(len(r["rankings"][arm][:5]) for r in rows),
        "matched_prior_grade_positions": matched,
        "unknown_or_ungraded_positions": unknown,
        "bounds_inclusive_counts": counts,
        "method": (
            "Reuse only identical query and identical old/new source_text; "
            "unknown or ungraded remains possible, not positive."
        ),
        "baseline_sha256": sha(args.baseline),
        "old_snapshot_sha256_uncompressed": old_sha,
        "prior_queries_sha256": sha(cases_path),
        "prior_grades_sha256": sha(grades_path),
    }
    write(args.output, output)
    print(json.dumps(output, ensure_ascii=False))


def baseline(args):
    from app.schemas.constraints import MealSearchConstraints
    from app.services import query_router, recommendations, search, semantic
    from app.services.craving_reranker import recipe_evidence
    from app.services.recommendations import recommend_from_candidates
    from app.services.semantic import Encoder
    from research.phase1.snapshot import candidates, load

    code_paths = [
        Path(__file__),
        BACKEND / "app/services/semantic.py",
        BACKEND / "app/services/query_router.py",
        BACKEND / "app/services/recommendations.py",
        BACKEND / "app/services/search.py",
    ]
    code_hashes = {p.relative_to(BACKEND).as_posix(): sha(p) for p in code_paths}
    output = args.output
    output.mkdir(parents=True, exist_ok=True)
    result_path = output / "baseline.json.gz"
    if result_path.exists():
        raise FileExistsError("Baseline already exists; choose a new sensitivity output directory")
    snapshot, snapshot_hash = load(args.snapshot)
    expected = "63120485ed1690b110a4b0f10af3f5333f79d48264adcd60b5033c80542abfa4"
    if snapshot_hash != expected and not args.sensitivity:
        raise ValueError(
            "Snapshot is not the frozen 908 snapshot; use --sensitivity in a new directory"
        )
    cohort_path = getattr(args, "cohort", COHORT)
    cohort = read(cohort_path)
    requests = cohort["rows"]
    if not requests or len({row["id"] for row in requests}) != len(requests):
        raise ValueError("Invalid frozen cohort")
    if cohort_path.resolve() == COHORT.resolve():
        if len(requests) != 124:
            raise ValueError("Default diagnostic cohort must contain all 124 requests")
    elif not args.sensitivity or not cohort.get("evidence_class"):
        raise ValueError("A separate cohort needs --sensitivity and its evidence class")
    recipes = candidates(snapshot)
    by_id = {r.id: r for r in recipes}
    sources = catalog_sources(snapshot)
    keys = {s["source_key"]: s["recipe_id"] for s in sources if s["source_key"]}
    for row in requests:
        if row.get("target_source_key") and row["target_source_key"] not in keys:
            raise ValueError("Fixed source target absent from snapshot")
    index = read(args.ordinary_index)["vectors"]
    encoder = Encoder(args.minilm)
    frozen_at = datetime.fromisoformat(snapshot["captured_at"])

    class Frozen(datetime):
        @classmethod
        def now(cls, tz=None):
            return frozen_at.astimezone(tz) if tz else frozen_at.replace(tzinfo=None)

    orders = {}
    with patch("app.services.recommendations.datetime", Frozen):
        for row in requests:
            key = json.dumps(row["constraints"], sort_keys=True)
            if key in orders:
                continue
            constraints = MealSearchConstraints(**row["constraints"], limit=100)
            ids = []
            while True:
                response = recommend_from_candidates(
                    recipes, constraints.model_copy(update={"offset": len(ids)})
                )
                ids.extend(item.id for item in response.recommendations)
                if len(ids) == response.total_feasible:
                    break
                if not response.recommendations:
                    raise ValueError("Phase 1 pagination stalled")
            validate_order(ids, ids)
            orders[key] = ids
    texts = {rid: semantic.recipe_text(recipe) for rid, recipe in by_id.items()}
    missing = [rid for rid, text in texts.items() if semantic.fingerprint(text) not in index]
    if missing:
        raise ValueError(f"Ordinary index missing {len(missing)} snapshot documents")
    ids = list(by_id)
    offsets = {rid: i for i, rid in enumerate(ids)}
    matrix = np.asarray([index[semantic.fingerprint(texts[rid])] for rid in ids], dtype=np.float32)
    documents = {
        str(r.id): {
            "name": r.name,
            "text": recipe_evidence(r),
            "source_url": r.import_record.source_url if r.import_record else None,
        }
        for r in recipes
    }
    results = []
    timings = []
    for row in requests:
        eligible = orders[json.dumps(row["constraints"], sort_keys=True)]
        historical_guard = semantic.query_status(row["text"])
        current_guard = query_router.serving_query_status(row["text"])
        multilingual_guard = query_router.serving_query_status(row["text"], multilingual=True)
        started = time.perf_counter()
        scores = matrix @ encoder.encode([row["text"]])[0]
        ranked = sorted(eligible, key=lambda rid: -round(float(scores[offsets[rid]]), 6))
        timings.append((time.perf_counter() - started) * 1000)
        historical = eligible if historical_guard else ranked
        current = eligible if current_guard else ranked
        validate_order(eligible, historical)
        results.append(
            {
                **row,
                "eligible": eligible,
                "target_id": keys.get(row.get("target_source_key")),
                "historical_guard": historical_guard,
                "current_guard": current_guard,
                "multilingual_guard": multilingual_guard,
                "answerability": "unknown",
                "rankings": {"arm0": historical, "ordinary_current_router": current},
            }
        )
    # The current router can rewrite a soft negation, so execute its real adapter.
    with (
        patch.object(recommendations, "datetime", Frozen),
        patch.object(recommendations, "verifier_enabled", return_value=False),
        patch.object(semantic, "verifier_enabled", return_value=False),
        patch.object(semantic, "load_vectors", return_value=index),
        patch.object(semantic, "get_encoder", return_value=encoder),
    ):
        for row in results:
            constraints = MealSearchConstraints(
                **row["constraints"], craving=row["text"], search_mode="ordinary", limit=100
            ).model_copy(update={"limit": max(1, len(recipes))})
            response = search.recommend_from_candidates(recipes, constraints)
            current = [item.id for item in response.recommendations]
            validate_order(row["eligible"], current)
            row["rankings"]["ordinary_current_router"] = current
            row["current_action"] = response.craving_status
    provenance = {
        "cohort_sha256": sha(cohort_path),
        "snapshot_sha256_uncompressed": snapshot_hash,
        "snapshot_file_sha256": sha(args.snapshot),
        "ordinary_index_sha256": sha(args.ordinary_index),
        "minilm_files": {
            p.name: sha(p) for p in (args.minilm / "model.onnx", args.minilm / "tokenizer.json")
        },
        "code_sha256": code_hashes,
        "capture_time": snapshot["captured_at"],
        "sensitivity": args.sensitivity,
    }
    result = {
        "evidence_class": cohort["evidence_class"],
        "provenance": provenance,
        "documents": documents,
        "source_projection": sources,
        "results": results,
        "cpu_query_ms": {
            "p50": float(np.percentile(timings, 50)),
            "p95": float(np.percentile(timings, 95)),
        },
    }
    if any(sha(BACKEND / name) != expected_hash for name, expected_hash in code_hashes.items()):
        raise ValueError("Serving code changed during the run; preserve this as an aborted run")
    write(result_path, result)
    summary(result, output / "baseline-summary.json")
    print(
        json.dumps(
            {"baseline": str(result_path), "queries": len(results), "snapshot": snapshot_hash},
            ensure_ascii=False,
        )
    )


def summary(data, path):
    rows = data["results"]
    arms = sorted({arm for row in rows for arm in row["rankings"]})
    target_rows = [row for row in rows if row.get("target_id") is not None]
    out = {
        "evidence_class": "proxy-only diagnostics, not human judgments or promotion gates",
        "requests": len(rows),
        "slices": dict(Counter(s for r in rows for s in r["slices"])),
        "empty_feasible": sum(not r["eligible"] for r in rows),
        "historical_guards": dict(Counter(r["historical_guard"] or "ranked" for r in rows)),
        "current_guards": dict(Counter(r["current_guard"] or "ranked" for r in rows)),
        "multilingual_guards": dict(Counter(r["multilingual_guard"] or "ranked" for r in rows)),
        "changed_guard": sum(r["historical_guard"] != r["current_guard"] for r in rows),
        "eligible_count_range": [
            min(len(r["eligible"]) for r in rows),
            max(len(r["eligible"]) for r in rows),
        ],
        "target_proxy": {arm: target_summary(target_rows, arm) for arm in arms},
        "answerability": {"human_answerable": 0, "human_unanswerable": 0, "unknown": len(rows)},
        "grade_bounds": {
            "complete_at_5": [0, sum(bool(r["eligible"]) for r in rows)],
            "useful_at_1": [0, sum(bool(r["eligible"]) for r in rows)],
            "denominator": len(rows),
            "meaning": "unreviewed grades: logical bounds only",
        },
        "cpu_query_ms": data.get("cpu_query_ms"),
        "arms_present": arms,
    }
    write(path, out)


def cpu(args):
    from app.schemas.constraints import MealSearchConstraints
    from app.services import culinary_hybrid, recommendations, search, semantic
    from app.services.semantic import Encoder
    from research.phase1.snapshot import candidates, load

    data = read(args.baseline)
    snapshot, snapshot_hash = load(args.snapshot)
    if snapshot_hash != data["provenance"]["snapshot_sha256_uncompressed"]:
        raise ValueError("CPU arms require the same frozen snapshot")
    if sha(args.cohort) != data["provenance"]["cohort_sha256"]:
        raise ValueError("Frozen cohort changed")
    if sha(args.ordinary_index) != data["provenance"]["ordinary_index_sha256"]:
        raise ValueError("Ordinary index changed")
    for stored_name, expected in data["provenance"]["code_sha256"].items():
        name = stored_name.replace("\\", "/")
        if name != "research/culinary_cards/run_ablation.py" and sha(BACKEND / name) != expected:
            raise ValueError(f"Frozen serving code changed: {name}")
    for name, expected in data["provenance"]["minilm_files"].items():
        if sha(args.minilm / name) != expected:
            raise ValueError(f"MiniLM differs from baseline: {name}")
    cards = read(args.cards)["cards"]
    sources = catalog_sources(snapshot)
    if len(cards) != len(sources) or any(
        card["recipe_id"] != source["recipe_id"]
        or card["source_key"] != source["source_key"]
        or card["source_sha256"] != digest(source)
        for card, source in zip(cards, sources, strict=True)
    ):
        raise ValueError("Cards do not match frozen source evidence")
    recipes = candidates(snapshot)
    encoder = Encoder(args.minilm)
    abstract_vectors = {}
    for start in range(0, len(cards), 8):
        batch = cards[start : start + 8]
        abstract_vectors.update(
            zip(
                (c["recipe_id"] for c in batch),
                encoder.encode([c["abstract"] for c in batch]),
                strict=True,
            )
        )
    engine = culinary_hybrid.HybridEngine(
        args.hybrid_model, args.hybrid_index, sha(args.hybrid_index)
    )
    ordinary_index = read(args.ordinary_index)["vectors"]
    settings = SimpleNamespace(experimental_search_enabled=True, culinary_hybrid_enabled=True)
    captured = datetime.fromisoformat(snapshot["captured_at"])

    class Frozen(datetime):
        @classmethod
        def now(cls, tz=None):
            return captured.astimezone(tz) if tz else captured.replace(tzinfo=None)

    times = []
    with (
        patch("app.services.recommendations.datetime", Frozen),
        patch.object(search, "get_settings", return_value=settings),
        patch.object(culinary_hybrid, "_load_engine", return_value=engine),
        patch.object(semantic, "get_encoder", return_value=encoder),
        patch.object(semantic, "load_vectors", return_value=ordinary_index),
        patch.object(semantic, "verifier_enabled", return_value=False),
        patch.object(recommendations, "verifier_enabled", return_value=False),
    ):
        # The adapter reads these settings even when its engine is already loaded.
        settings.culinary_hybrid_model_dir = str(args.hybrid_model)
        settings.culinary_hybrid_index_path = str(args.hybrid_index)
        settings.culinary_hybrid_index_sha256 = sha(args.hybrid_index)
        for row in data["results"]:
            eligible = row["eligible"]
            vector = encoder.encode([row["text"]])[0]
            scores = {rid: float(abstract_vectors[rid] @ vector) for rid in eligible}
            card_order = sorted(eligible, key=lambda rid: -round(scores[rid], 6))
            row["rankings"]["arm1"] = eligible if row["historical_guard"] else card_order
            constraints = MealSearchConstraints(
                **row["constraints"], craving=row["text"], search_mode="experimental", limit=100
            )
            constraints = constraints.model_copy(update={"limit": max(1, len(recipes))})
            started = time.perf_counter()
            response = search.recommend_from_candidates(recipes, constraints)
            times.append((time.perf_counter() - started) * 1000)
            rank = [item.id for item in response.recommendations]
            validate_order(eligible, rank)
            row["rankings"]["arm2"] = rank
            row["arm2_action"] = {
                "status": response.craving_status,
                "experimental_status": response.experimental_status,
                "fallback": response.experimental_fallback_reason,
                "answerability": response.craving_answerability,
            }
            validate_order(eligible, row["rankings"]["arm1"])
    data["provenance"]["cpu_arms"] = {
        "baseline_sha256": sha(args.baseline),
        "cards_sha256": sha(args.cards),
        "hybrid_index_sha256": sha(args.hybrid_index),
        "hybrid_model_files": {p.name: sha(p) for p in args.hybrid_model.iterdir() if p.is_file()},
        "search_sha256": sha(BACKEND / "app/services/search.py"),
        "hybrid_sha256": sha(BACKEND / "app/services/culinary_hybrid.py"),
        "runner_sha256": sha(Path(__file__)),
    }
    data["cpu_full_adapter_ms"] = {
        "p50": float(np.percentile(times, 50)),
        "p95": float(np.percentile(times, 95)),
    }
    args.output.mkdir(parents=True, exist_ok=True)
    out = args.output / "cpu-arms.json.gz"
    if out.exists():
        raise FileExistsError("CPU arms already exist; preserve the original run")
    write(out, data)
    summary(data, args.output / "cpu-summary.json")
    print(json.dumps({"cpu_arms": str(out), "queries": len(data["results"])}))


def gpu(args):
    # Explicit invocation only after the independent compiler releases the GPU.
    from app.services.craving_pipeline import load_pipeline
    from app.services.craving_plan import MODEL_FILES as LARGE_FILES
    from app.services.craving_reranker import MODEL_FILES as SMALL_FILES

    data = read(args.baseline)
    checkpoint = args.output / "arm3-checkpoint.json.gz"
    args.output.mkdir(parents=True, exist_ok=True)
    for directory, files in [(args.reranker, SMALL_FILES), (args.verifier, LARGE_FILES)]:
        for name, expected in files.items():
            if sha(directory / name) != expected:
                raise ValueError(f"Pinned model mismatch: {name}")
    signature = {
        "baseline_sha256": sha(args.baseline),
        "cohort_sha256": sha(args.cohort),
        "pipeline_sha256": sha(BACKEND / "app/services/craving_pipeline.py"),
        "reranker_files": SMALL_FILES,
        "verifier_files": LARGE_FILES,
        "source_sha256": {
            name: sha(BACKEND / "app/services" / name)
            for name in (
                "craving_pipeline.py",
                "craving_plan.py",
                "craving_reranker.py",
                "craving_verifier.py",
            )
        },
    }
    if data["provenance"]["cohort_sha256"] != signature["cohort_sha256"]:
        raise ValueError("Frozen cohort changed")
    saved = read(checkpoint) if checkpoint.exists() else {"signature": signature, "results": {}}
    if saved["signature"] != signature:
        raise ValueError("Arm3 checkpoint provenance changed")
    pending = [r for r in data["results"] if r["id"] not in saved["results"]]
    if not pending:
        print("Arm3 checkpoint already complete")
        return
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
    pipeline = load_pipeline(args.reranker, args.verifier)
    docs = {int(k): v["text"] for k, v in data["documents"].items()}
    names = {int(k): v["name"] for k, v in data["documents"].items()}
    for row in pending:
        order = row["rankings"]["arm0"]
        # Both guards must permit GPU evaluation; the unchanged order is not a model result.
        guarded = row["historical_guard"] or row["current_guard"] or not order
        started = time.perf_counter()
        ranking = order if guarded else pipeline.rank(row["text"], order, docs, names)[0]
        validate_order(row["eligible"], ranking)
        saved["results"][row["id"]] = {
            "ranking": ranking,
            "applied": not bool(guarded),
            "milliseconds": round((time.perf_counter() - started) * 1000, 3),
        }
        write(checkpoint, saved)
        print(f"Arm3 {len(saved['results'])}/{len(data['results'])}: {row['id']}", flush=True)


def packet(args):
    data = read(args.input)
    if args.arm3:
        checkpoint = read(args.arm3)
        if (
            checkpoint["signature"]["baseline_sha256"]
            != data["provenance"]["cpu_arms"]["baseline_sha256"]
        ):
            raise ValueError("Arm3 and CPU arms use different baselines")
        if set(checkpoint["results"]) != {row["id"] for row in data["results"]}:
            raise ValueError("Arm3 checkpoint is incomplete")
        for row in data["results"]:
            result = checkpoint["results"][row["id"]]
            validate_order(row["eligible"], result["ranking"])
            row["rankings"]["arm3"] = result["ranking"]
            row["arm3_applied"] = result["applied"]
    arms = ("arm0", "arm1", "arm2", "arm3") if args.arm3 else ("arm0",)
    rng = random.Random(20261202)
    queries, mapping = [], {}
    sources = {source["recipe_id"]: source for source in data["source_projection"]}
    for row in data["results"]:
        pool = sorted({rid for arm in arms for rid in row["rankings"][arm][:5]})
        rng.shuffle(pool)
        cards = []
        for rid in pool:
            card_id = f"{rng.getrandbits(128):032x}"
            doc = data["documents"][str(rid)]
            source = {k: v for k, v in sources[rid].items() if k not in {"recipe_id", "source_key"}}
            mapping[card_id] = {"query_id": row["id"], "recipe_id": rid}
            cards.append(
                {
                    "card_id": card_id,
                    "name": doc["name"],
                    "evidence": source,
                    "source_url": doc["source_url"],
                }
            )
        queries.append(
            {
                "id": row["id"],
                "text": row["text"],
                "constraints": row["constraints"],
                "guarded": bool(row["historical_guard"]),
                "cards": cards,
            }
        )
    args.output.mkdir(parents=True, exist_ok=True)
    if (args.output / "review-packet.json.gz").exists():
        raise FileExistsError("Review packet already exists")
    write(args.output / "review-packet.json.gz", {"scope": list(arms), "queries": queries})
    write(args.output / "review-map.json.gz", mapping)
    write(
        args.output / "review-manifest.json",
        {
            "input_sha256": sha(args.input),
            "arm3_sha256": sha(args.arm3) if args.arm3 else None,
            "packet_sha256": sha(args.output / "review-packet.json.gz"),
            "map_sha256": sha(args.output / "review-map.json.gz"),
            "scope": list(arms),
            "human_grades": 0,
        },
    )
    if args.arm3:
        all_requests = [
            {**row, "rankings": {arm: row["rankings"][arm] for arm in arms}}
            for row in data["results"]
        ]
        comparable = [
            row
            for row in all_requests
            if row["arm3_applied"] and row["arm2_action"]["experimental_status"] == "applied"
        ]
        write(args.output / "four-arm-run.json.gz", {**data, "results": all_requests})
        write(args.output / "four-arm-applied.json.gz", {**data, "results": comparable})
        write(args.output / "four-arm-all-actions.json.gz", data)
        summary(data, args.output / "four-arm-summary.json")
    print(json.dumps({"scope": arms, "queries": len(queries), "pairs": len(mapping)}))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("baseline")
    p.add_argument("--cohort", type=Path, default=COHORT)
    p.add_argument("--snapshot", type=Path, required=True)
    p.add_argument("--ordinary-index", type=Path, required=True)
    p.add_argument("--minilm", type=Path, default=BACKEND / ".semantic-model")
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--sensitivity", action="store_true")
    p.set_defaults(func=baseline)
    p = sub.add_parser("prior-proxy")
    p.add_argument("--arm", choices=("arm0", "arm1", "arm2", "arm3"), default="arm0")
    p.add_argument("--baseline", type=Path, required=True)
    p.add_argument("--snapshot", type=Path, required=True)
    p.add_argument(
        "--old-snapshot", type=Path, default=ROOT.parent / "asian_catalog/catalog_expanded.json.gz"
    )
    p.add_argument("--output", type=Path, required=True)
    p.set_defaults(func=prior_proxy)
    p = sub.add_parser("cpu")
    p.add_argument("--cohort", type=Path, default=COHORT)
    p.add_argument("--baseline", type=Path, required=True)
    p.add_argument("--snapshot", type=Path, required=True)
    p.add_argument("--ordinary-index", type=Path, required=True)
    p.add_argument("--cards", type=Path, required=True)
    p.add_argument("--hybrid-index", type=Path, required=True)
    p.add_argument("--hybrid-model", type=Path, required=True)
    p.add_argument("--minilm", type=Path, default=BACKEND / ".semantic-model")
    p.add_argument("--output", type=Path, required=True)
    p.set_defaults(func=cpu)
    p = sub.add_parser("arm3")
    p.add_argument("--cohort", type=Path, default=COHORT)
    p.add_argument("--baseline", type=Path, required=True)
    p.add_argument("--reranker", type=Path, required=True)
    p.add_argument("--verifier", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.set_defaults(func=gpu)
    p = sub.add_parser("packet")
    p.add_argument("--input", type=Path, required=True)
    p.add_argument("--arm3", type=Path)
    p.add_argument("--output", type=Path, required=True)
    p.set_defaults(func=packet)
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
