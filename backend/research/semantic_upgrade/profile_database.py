"""Paired development-only, read-only catalog load/evaluation measurements."""

import argparse
import gc
import hashlib
import json
import statistics
import time
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import engine_for_url
from app.data.seed_catalog import check_development_target
from app.repositories.recipes import list_recipe_candidates
from app.schemas.constraints import MealSearchConstraints
from app.services.recommendations import recommend_from_candidates


def measure(expected_host: str, samples: int) -> dict:
    if not 1 <= samples <= 5:
        raise ValueError("Use one to five paired samples to bound database transfer")
    url = get_settings().sqlalchemy_database_url
    check_development_target(url, expected_host)
    engine = engine_for_url(url)
    rows = []
    try:
        for pair in range(samples):
            # Alternate which implementation runs first in successive pairs.
            for serving in [False, True] if pair % 2 == 0 else [True, False]:
                gc.collect()
                with Session(engine) as session, session.begin():
                    session.execute(
                        text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
                    )
                    started = time.perf_counter()
                    recipes = list_recipe_candidates(session, serving=serving)
                    loaded = time.perf_counter()
                    response = recommend_from_candidates(
                        recipes,
                        MealSearchConstraints(budget=None, recipe_scope="all", limit=5),
                    )
                    evaluated = time.perf_counter()
                    payload = response.model_dump_json().encode()
                    serialized = time.perf_counter()
                    rows.append(
                        {
                            "pair": pair,
                            "serving_projection": serving,
                            "load_ms": (loaded - started) * 1000,
                            "evaluate_ms": (evaluated - loaded) * 1000,
                            "serialize_ms": (serialized - evaluated) * 1000,
                            "total_ms": (serialized - started) * 1000,
                            "feasible": response.total_feasible,
                            "response_bytes": len(payload),
                            "response_sha256": hashlib.sha256(payload).hexdigest(),
                            "catalog_revision": response.catalog_revision,
                        }
                    )
    finally:
        engine.dispose()
    identical = len({r["response_sha256"] for r in rows}) == 1
    return {
        "policy": "paired-read-projection-v1",
        "target": "explicit-development-read-only",
        "scope": "all",
        "samples": rows,
        "identical_response_fingerprints": identical,
        "medians": {
            label: {
                field: statistics.median(r[field] for r in rows if r["serving_projection"] == flag)
                for field in ("load_ms", "evaluate_ms", "serialize_ms", "total_ms")
            }
            for label, flag in (("full", False), ("projected", True))
        },
        "limitations": "Local network/host observation; not Railway HTTP or physical Android. "
        "If fingerprints differ, investigate evidence changes before attributing performance.",
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expected-host", required=True)
    parser.add_argument("--samples", type=int, default=3)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = measure(args.expected_host, args.samples)
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in result.items() if k != "samples"}, indent=2))
