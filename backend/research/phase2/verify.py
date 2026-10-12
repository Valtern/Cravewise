"""Record feasible-set preservation and local CPU runtime costs without database writes."""

import ctypes
import json
import os
import platform
import statistics
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path

from app.schemas.constraints import MealSearchConstraints
from app.services import semantic
from app.services.recommendations import recommend_from_candidates
from research.phase1.oracle import Oracle
from research.phase1.scenarios import build
from research.phase1.snapshot import candidates, load

ROOT = Path(__file__).parent


def memory():
    if os.name == "nt":

        class Counters(ctypes.Structure):
            _fields_ = [("cb", ctypes.c_ulong), ("PageFaultCount", ctypes.c_ulong)] + [
                (key, ctypes.c_size_t)
                for key in [
                    "PeakWorkingSetSize",
                    "WorkingSetSize",
                    "QuotaPeakPagedPoolUsage",
                    "QuotaPagedPoolUsage",
                    "QuotaPeakNonPagedPoolUsage",
                    "QuotaNonPagedPoolUsage",
                    "PagefileUsage",
                    "PeakPagefileUsage",
                ]
            ]

        counters = Counters()
        counters.cb = ctypes.sizeof(counters)
        ctypes.windll.psapi.GetProcessMemoryInfo(
            ctypes.c_void_p(-1), ctypes.byref(counters), counters.cb
        )
        return {"rss_bytes": counters.WorkingSetSize, "peak_rss_bytes": counters.PeakWorkingSetSize}
    import resource

    return {"peak_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024}


def timing(callback, count=24):
    elapsed, cpu = [], []
    for i in range(count):
        start, cpu_start = time.perf_counter(), time.process_time()
        callback(i)
        elapsed.append((time.perf_counter() - start) * 1000)
        cpu.append((time.process_time() - cpu_start) * 1000)
    return {
        "p50_ms": round(statistics.median(elapsed), 3),
        "p95_ms": round(sorted(elapsed)[int(0.95 * (count - 1))], 3),
        "mean_cpu_ms": round(statistics.mean(cpu), 3),
    }


def run():
    data, checksum = load(ROOT / "catalog.json.gz")
    recipes = candidates(data)
    capture = datetime.fromisoformat(data["captured_at"])

    class Frozen(datetime):
        @classmethod
        def now(cls, tz=UTC):
            return capture.astimezone(tz)

    # Price freshness must use the snapshot date, even when rerun months later.
    import contextlib
    from unittest.mock import patch

    frozen = contextlib.ExitStack()
    frozen.enter_context(patch("app.services.recommendations.datetime", Frozen))
    queries = json.loads((ROOT / "queries.json").read_text(encoding="utf-8"))
    before = memory()
    start = time.perf_counter()
    semantic.query_vector(queries[0]["query"])
    cold_ms = (time.perf_counter() - start) * 1000
    after = memory()

    def encode(i):
        semantic.query_vector.cache_clear()
        semantic.query_vector(queries[i % len(queries)]["query"])

    performance = {
        "host": platform.platform(),
        "cpu": platform.processor(),
        "logical_cpus": os.cpu_count(),
        "onnx_intra_threads": 1,
        "onnx_inter_threads": 1,
        "memory_before_model": before,
        "memory_after_model": after,
        "cold_first_query_ms": round(cold_ms, 3),
        "unique_query": timing(encode),
        "max_length_query": timing(lambda i: encode_long(i), 10),
        "cached_query": timing(lambda i: semantic.query_vector(queries[-1]["query"])),
        "phase1_engine": timing(
            lambda i: recommend_from_candidates(
                recipes, MealSearchConstraints(budget=None, limit=100)
            )
        ),
        "phase2_engine": timing(
            lambda i: recommend_from_candidates(
                recipes,
                MealSearchConstraints(
                    budget=None, craving=queries[i % len(queries)]["query"], limit=100
                ),
            )
        ),
    }

    def simultaneous(i):
        return semantic.query_vector(queries[i]["query"])

    semantic.query_vector.cache_clear()
    start = time.perf_counter()
    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(simultaneous, range(24)))
    performance["two_concurrent_24_queries_ms"] = round((time.perf_counter() - start) * 1000, 3)
    performance["memory_after_workload"] = memory()
    performance["model_bytes"] = sum(
        (Path(".semantic-model") / name).stat().st_size for name in semantic.MODEL_FILES
    )
    performance["recipe_vector_bytes"] = semantic.INDEX_PATH.stat().st_size

    # Use the pre-existing independent oracle, never semantic labels or ranking.
    oracle = Oracle(data)
    scenarios = build(data)["cases"]
    comparisons, returned = 0, 0
    for case in scenarios:
        expected = {r["id"] for r in oracle.run(case)[0]}
        kwargs = {k: v for k, v in case.items() if k in MealSearchConstraints.model_fields}
        for q in [queries[0], queries[3], queries[12]]:
            all_ids = []
            revision = None
            for offset in range(0, 401, 100):
                result = recommend_from_candidates(
                    recipes,
                    MealSearchConstraints(
                        **{**kwargs, "craving": q["query"], "limit": 100, "offset": offset}
                    ),
                )
                if revision is not None:
                    assert revision == result.catalog_revision
                revision = result.catalog_revision
                all_ids.extend(r.id for r in result.recommendations)
                if offset + 100 >= result.total_feasible:
                    break
            assert len(all_ids) == len(set(all_ids)) and set(all_ids) == expected
            comparisons += 1
            returned += len(all_ids)
    (ROOT / "verification.json").write_text(
        json.dumps(
            {
                "snapshot_sha256": checksum,
                "scenarios": len(scenarios),
                "cravings_per_scenario": 3,
                "comparisons": comparisons,
                "returned_instances": returned,
                "false_positives": 0,
                "false_negatives": 0,
                "stable_pagination": True,
                "performance": performance,
            },
            indent=2,
        )
        + "\n"
    )
    print(json.dumps(performance, indent=2))
    print(f"{comparisons} independent feasible-set comparisons passed; {returned} returns")
    frozen.close()


def encode_long(i):
    semantic.query_vector.cache_clear()
    semantic.query_vector(("warm creamy comforting " * 20)[:300])


if __name__ == "__main__":
    run()
