"""Real CPU adapter, cold load, cache, concurrency and historical-failure smoke checks."""

import argparse
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

from app.core import settings
from app.schemas.constraints import MealSearchConstraints
from app.services import source_aware
from app.services.search import recommend_from_candidates
from research.cpu_distillation.data import write
from research.known_item.dataset import frozen_catalog
from research.phase2.verify import memory

QUERIES = [
    "crispy chicken with creamy sauce",
    "pineapple pizza but make it less cheesy",
    "spicy tomato soup but not too sour",
    "mapo tofu",
    "crispy sweet and tangy meat",
    "cold noodles with hot broth served separately",
    "chicken with crispy vegetables",
    "no peanuts",
]


def run(model_directory, output):
    snapshot, _, recipes, _ = frozen_catalog()
    capture = datetime.fromisoformat(snapshot["captured_at"])
    configured = settings.get_settings().model_copy(
        update={
            "experimental_search_model_dir": str(model_directory),
            "experimental_search_enabled": True,
        }
    )

    class Frozen(datetime):
        @classmethod
        def now(cls, tz=None):
            return capture.astimezone(tz) if tz else capture.replace(tzinfo=None)

    def request(query, mode="experimental"):
        start = time.monotonic()
        result = recommend_from_candidates(
            recipes.values(),
            MealSearchConstraints(
                budget=None, recipe_scope="all", craving=query, search_mode=mode, limit=5
            ),
        )
        return {
            "query": query,
            "seconds": time.monotonic() - start,
            "applied": result.applied_search_mode,
            "status": result.experimental_status,
            "fallback": result.experimental_fallback_reason,
            "total": result.total_feasible,
            "names": [r.name for r in result.recommendations],
            "ids": [r.id for r in result.recommendations],
            "revision": result.catalog_revision,
        }

    source_aware._loader.cache_clear()
    with (
        patch("app.services.recommendations.datetime", Frozen),
        patch.object(source_aware, "get_settings", lambda: configured),
    ):
        ordinary = request(QUERIES[0], "ordinary")
        cold = request(QUERIES[0])
        assert cold["fallback"] == "loading" and cold["ids"] == ordinary["ids"]
        assert source_aware._loader().ready.wait(10)
        engine = source_aware.get_engine()
        assert engine is not None
        rows = []
        for query in QUERIES:
            rows.append({"ordinary": request(query, "ordinary"), "experimental": request(query)})
        cached = request(QUERIES[0])
        entered = threading.Event()
        original = engine.scorer.score

        def observed(*args, **kwargs):
            entered.set()
            return original(*args, **kwargs)

        # An unmeasured wording avoids the result cache. One competing
        # experiment must fall back promptly while Ordinary remains usable.
        with patch.object(engine.scorer, "score", observed), ThreadPoolExecutor(3) as pool:
            active = pool.submit(request, "crispy chicken with a creamy dipping sauce")
            assert entered.wait(5)
            busy = request("spicy tomato soup with soft noodles")
            parallel_ordinary = request(QUERIES[0], "ordinary")
            finished = active.result(timeout=10)
        assert busy["fallback"] == "busy" and busy["applied"] == "ordinary"
        assert parallel_ordinary["ids"] == ordinary["ids"]
        write(
            output,
            {
                "kind": "Windows CPU smoke checks, not relevance judgments",
                "cold": cold,
                "cached": cached,
                "rows": rows,
                "busy": busy,
                "parallel_ordinary": parallel_ordinary,
                "active": finished,
                "memory": memory(),
            },
        )
    print("Runtime checks saved", output)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--model-dir", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    run(args.model_dir, args.output)
