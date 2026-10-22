"""One held-out pass after selection: complete rankings and explicit pooled judgments."""

import gc
import math
import random
import statistics

from research.cpu_distillation.data import SEED, STRESS, digest, read, write
from research.cpu_distillation.models import expected, permutation


def metric(order, labels):
    if any(str(rid) not in labels for rid in order[:5]):
        raise ValueError("Unjudged top-five recipe; never impute irrelevance")
    classes = {int(rid): max(range(4), key=lambda i: row[i]) for rid, row in labels.items()}
    grade = {rid: 3 - i for rid, i in classes.items()}

    def dcg(values):
        return sum((2**g - 1) / math.log2(i + 2) for i, g in enumerate(values[:5]))

    ideal = dcg(sorted(grade.values(), reverse=True))
    return {
        "useful_p5": sum(classes[rid] <= 1 for rid in order[:5]) / 5,
        "complete_p5": sum(classes[rid] == 0 for rid in order[:5]) / 5,
        "pooled_ndcg5": dcg([grade[rid] for rid in order[:5]]) / ideal if ideal else 0.0,
        "uncertain_top5": sum(max(labels[str(rid)]) < 0.5 for rid in order[:5]) / 5,
    }


def rankings(payload, students):
    import numpy as np

    from research.cpu_distillation.cpu import CPUModel

    ids = sorted(map(int, payload["documents"]))
    documents = payload["documents"]
    selected = [q for q in payload["queries"] if q["split"] == "test"]
    result = {q["id"]: {"baseline": payload["baseline_orders"][q["id"]]} for q in selected}
    for name, directory, quantized in [
        ("student_a", "bi", True),
        ("student_a_fp32", "bi", False),
        ("untrained_fp32", "control", False),
    ]:
        model = CPUModel(students / directory, "bi", quantized=quantized)
        vectors = model.encode([documents[str(rid)]["semantic_text"] for rid in ids])
        if name == "student_a":
            np.savez_compressed(
                students / directory / "index.npz", ids=np.array(ids), vectors=vectors
            )
            write(
                students / directory / "index.json",
                {
                    "model_sha256": digest(
                        (students / directory / "student-int8.onnx").read_bytes()
                    ),
                    "documents_sha256": digest(documents),
                    "index_sha256": digest((students / directory / "index.npz").read_bytes()),
                },
            )
        for query in selected:
            scores = vectors @ model.encode([query["text"]])[0]
            if not np.isfinite(scores).all():
                raise ValueError("Nonfinite held-out embedding")
            result[query["id"]][name] = permutation(
                result[query["id"]]["baseline"], dict(zip(ids, scores.tolist(), strict=True))
            )
        del model, vectors
        gc.collect()
    model = CPUModel(students / "cross", "cross")
    for query in selected:
        order = result[query["id"]]["baseline"]
        values = model.scores(
            query["text"], [documents[str(rid)]["evidence"] for rid in order[:50]]
        )
        result[query["id"]]["student_b"] = permutation(
            order, dict(zip(order[:50], values, strict=True)), 50
        )
    return result


def summarize(queries, results):
    variants = list(next(iter(results.values()))["metrics"])
    summary = {}
    for name in variants:
        summary[name] = {
            key: statistics.mean(row["metrics"][name][key] for row in results.values())
            for key in ["useful_p5", "complete_p5", "pooled_ndcg5", "uncertain_top5"]
        }
    groups = sorted({q["group"] for q in queries})
    intervals = {}
    for name in ["student_a", "student_b", "teacher"]:
        by_group = [
            statistics.mean(
                results[q["id"]]["metrics"][name]["useful_p5"]
                - results[q["id"]]["metrics"]["baseline"]["useful_p5"]
                for q in queries
                if q["group"] == group
            )
            for group in groups
        ]
        rng = random.Random(SEED)
        boot = sorted(statistics.mean(rng.choices(by_group, k=len(groups))) for _ in range(5000))
        intervals[name] = {
            "mean_useful_p5_difference": statistics.mean(by_group),
            "group_bootstrap_95": [boot[124], boot[4874]],
            "groups": len(groups),
        }
    subsets = {}
    for subset, stress in [("stress", True), ("sampled", False)]:
        rows = [results[q["id"]] for q in queries if (q["anchor_id"] in STRESS) == stress]
        subsets[subset] = (
            {
                name: {
                    key: statistics.mean(row["metrics"][name][key] for row in rows)
                    for key in ["useful_p5", "complete_p5", "pooled_ndcg5"]
                }
                for name in variants
            }
            if rows
            else {}
        )
    return {
        "means": summary,
        "subsets": subsets,
        "paired_differences": intervals,
        "queries": len(queries),
        "groups": len(groups),
        "judgment": "Qwen argmax A/B/C/D; not independent human relevance",
        "ndcg_ideal": "pooled judged candidates, exponential gains 7/3/1/0",
        "uncertainty": "top-five fraction whose highest class probability is below 0.5",
    }


def run(directory, students, teacher_root):
    from research.cpu_distillation import teacher

    if (directory / "evaluation.json.gz").exists():
        raise ValueError("Held-out evaluation already exists; do not silently retest")
    freeze = read(students / "selection-freeze.json")
    for name, exports in freeze["exports"].items():
        for dtype, key in [("fp32", "fp32_sha256"), ("int8", "int8_sha256")]:
            if digest((students / name / f"student-{dtype}.onnx").read_bytes()) != exports[key]:
                raise ValueError("Post-selection model changed")
    payload = read(directory / "payload.json.gz")
    queries = read(directory / "queries-test.json")
    orders = rankings(payload, students)
    pipeline = teacher.load(teacher_root)
    results = {}
    for query in queries:
        candidates = orders[query["id"]]
        pool = list(dict.fromkeys(rid for order in candidates.values() for rid in order[:5]))
        rng = random.Random(SEED + query["anchor_id"])
        negatives = rng.sample(candidates["baseline"], 10)
        observed = teacher.run_query(
            pipeline,
            query["text"],
            candidates["baseline"],
            payload["documents"],
            extra_ids=[*pool, *negatives],
        )
        candidates["teacher"] = observed["order"]
        for order in candidates.values():
            if len(order) != len(set(order)) or set(order) != set(candidates["baseline"]):
                raise ValueError("Held-out Phase 1 membership changed")
        labels = observed["labels"]
        for row in labels.values():
            expected(row)
        results[query["id"]] = {
            "orders": candidates,
            "teacher": observed,
            "metrics": {name: metric(order, labels) for name, order in candidates.items()},
        }
        write(
            directory / "evaluation.json.gz",
            {
                "results": results,
                "complete": len(results) == len(queries),
                "teacher_metadata": teacher.metadata(),
                "selection_freeze_sha256": digest(
                    (students / "selection-freeze.json").read_bytes()
                ),
            },
        )
        print({"heldout_done": len(results), "total": len(queries)}, flush=True)
    report = summarize(queries, results)
    write(directory / "evaluation-summary.json", report)
    print(report, flush=True)
