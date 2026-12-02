"""Time the real ASGI recommendation endpoint against an isolated public catalog."""

import argparse
import gc
import hashlib
import json
import platform
import statistics
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.core.database import Base, get_session
from app.core.settings import Settings
from app.main import create_app
from app.services import semantic
from research.cpu_distillation.cpu import peak_ram
from research.culinary_cards.catalog_replay import seed_public
from research.phase1.snapshot import load

QUERIES = [
    ("冷たい麺をつゆにつけて食べたい", {}),
    ("soft tofu in a spicy broth", {}),
    ("麻婆豆腐加辣", {}),
    ("no oven for dinner", {"recipe_scope": "meals", "budget": 300}),
    ("pan-fried rice with egg", {"recipe_scope": "meals", "restrictions": ["pork"]}),
    ("roasted carrots with crisp edges", {}),
    ("my potato dumplings in browned butter", {}),
    ("冰涼的蕎麥麵", {}),
]


def benchmark(args):
    settings = Settings(
        _env_file=None,
        database_url=None,
        rate_limit_enabled=False,
    )
    if args.mode == "experimental":
        settings.culinary_hybrid_enabled = True
        settings.culinary_hybrid_model_dir = str(args.model)
        settings.culinary_hybrid_index_path = str(args.index)
        settings.culinary_hybrid_index_sha256 = hashlib.sha256(args.index.read_bytes()).hexdigest()
    snapshot, snapshot_hash = load(args.snapshot)
    with TemporaryDirectory() as folder:
        engine = create_engine(f"sqlite:///{Path(folder, 'public.db').as_posix()}")
        Base.metadata.create_all(engine)
        with Session(engine) as session, session.begin():
            seed_public(session, snapshot)
        del snapshot
        gc.collect()

        def public_session():
            with Session(engine) as db:
                yield db

        app = create_app(settings)
        app.dependency_overrides[get_session] = public_session
        observations = []
        start_cpu = time.process_time()
        try:
            with (
                TestClient(app) as client,
                patch("app.services.search.get_settings", return_value=settings),
                patch.object(semantic, "INDEX_PATH", args.ordinary_index),
            ):
                for repeat in range(args.repeats):
                    for query, constraints in QUERIES:
                        payload = {
                            "recipe_scope": "all",
                            "budget": None,
                            "limit": 5,
                            "craving": query,
                            "search_mode": args.mode,
                            **constraints,
                        }
                        start = time.perf_counter()
                        response = client.post("/api/v1/recommendations", json=payload)
                        elapsed = (time.perf_counter() - start) * 1000
                        response.raise_for_status()
                        result = response.json()
                        if (
                            args.mode == "experimental"
                            and result["applied_search_mode"] != args.mode
                        ):
                            raise ValueError(
                                f"Hybrid {result['experimental_status']} for {query!r}"
                            )
                        observations.append(
                            {
                                "query": query,
                                "elapsed_ms": round(elapsed, 3),
                                "repeat": repeat,
                                "feasible": result["total_feasible"],
                                "status": result["craving_status"],
                            }
                        )
        finally:
            engine.dispose()
    warm = [o["elapsed_ms"] for o in observations[1:]]
    return {
        "scope": "Local ASGI and SQLite. Sequential requests. First call cold. Excludes WAN.",
        "platform": platform.platform(),
        "mode": args.mode,
        "peak_process_bytes_including_fixture_setup": peak_ram(),
        "snapshot_sha256": snapshot_hash,
        "process_cpu_seconds": time.process_time() - start_cpu,
        "first_ms": observations[0]["elapsed_ms"],
        "warm_observations": len(warm),
        "warm_p50_ms": statistics.median(warm),
        "warm_p95_ms": float(np.percentile(warm, 95)),
        "observations": observations,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("snapshot", "ordinary-index", "output"):
        parser.add_argument("--" + arg, type=Path, required=True)
    parser.add_argument("--model", type=Path)
    parser.add_argument("--index", type=Path)
    parser.add_argument("--mode", choices=("ordinary", "experimental"), required=True)
    parser.add_argument("--repeats", type=int, default=4)
    args = parser.parse_args()
    if args.mode == "experimental" and not (args.model and args.index):
        parser.error("experimental requires a model and index")
    if args.repeats < 1:
        parser.error("repeats must be at least one")
    args.output.write_text(
        json.dumps(benchmark(args), indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
