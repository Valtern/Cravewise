"""Replay actual serving entry points over the full eligible snapshot using local CPU models."""

import argparse
import time
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

from app.core.settings import get_settings
from app.schemas.constraints import MealSearchConstraints
from app.services import search, source_aware
from research.cpu_distillation.data import read, write
from research.known_item.dataset import frozen_catalog

ROOT = Path(__file__).parent


def run(model_dir, destination, historical=False):
    snapshot, sha, recipes, eligible = frozen_catalog()
    now = datetime.fromisoformat(snapshot["captured_at"])
    cases = (
        [
            {"id": row["id"], "query": row["text"]}
            for row in read(ROOT.parent / "dish_stage/results.json.gz")["rows"]
        ]
        if historical
        else read(ROOT / "fresh.json")
    )
    engine = source_aware.SourceAwareEngine(model_dir)

    class Frozen(datetime):
        @classmethod
        def now(cls, tz=None):
            return now.astimezone(tz) if tz else now.replace(tzinfo=None)

    rows = []
    with (
        patch("app.services.recommendations.datetime", Frozen),
        patch.object(source_aware, "get_engine", return_value=engine),
        patch.object(get_settings(), "experimental_search_enabled", True),
    ):
        for case in cases:
            by_mode = {}
            for mode in ("ordinary", "experimental"):
                constraints = MealSearchConstraints(
                    craving=case["query"], budget=None, recipe_scope="all", search_mode=mode
                ).model_copy(update={"limit": len(recipes)})
                start = time.perf_counter()
                result = search.recommend_from_candidates(recipes.values(), constraints)
                elapsed = time.perf_counter() - start
                order = [x.id for x in result.recommendations]
                assert sorted(order) == sorted(eligible)
                by_mode[mode] = {
                    "order": order,
                    "status": result.craving_status,
                    "applied": result.applied_search_mode,
                    "fallback": result.experimental_fallback_reason,
                    "seconds": round(elapsed, 4),
                }
            rows.append({"id": case["id"], **by_mode})
            print(case["id"], by_mode["experimental"]["seconds"], flush=True)
    write(destination, {"snapshot_sha256": sha, "eligible": eligible, "rows": rows})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--nli-model", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument(
        "--historical", action="store_true", help="Replay the 48 consumed and 25 source controls"
    )
    args = parser.parse_args()
    run(args.nli_model, args.output, args.historical)
