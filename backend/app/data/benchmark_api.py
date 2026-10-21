"""Bounded offline API benchmark against the pinned catalog and isolated SQLite."""

import argparse
import asyncio
import json
from collections import Counter
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter

import httpx
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session

from app.core.database import Base, get_session
from app.core.settings import Settings
from app.data.ingestion.mappings import PRACTICAL_CATALOG
from app.data.promote_discovery_catalog import promote_discovery_catalog
from app.data.promote_practical_prices import promote_practical_prices
from app.data.promote_quantity_estimates import promote_quantity_estimates
from app.data.promote_real_catalog import promote_real_catalog
from app.data.promote_reviewed_catalog import promote_reviewed_catalog
from app.data.recipe_quality import promote_quality
from app.data.seed_catalog import load_catalog, seed_catalog
from app.main import create_app


async def run(engine) -> dict:
    app = create_app(Settings(_env_file=None, recommendation_rate_limit=1000))

    def sessions():
        with Session(engine) as db:
            yield db

    app.dependency_overrides[get_session] = sessions
    queries = []

    def record_query(*args):
        queries.append(1)

    event.listen(engine, "before_cursor_execute", record_query)
    results = {}
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        for scope in ["all", "meals"]:
            times, sizes, wire_sizes, query_counts = [], [], [], []
            for _ in range(5):
                queries.clear()
                start = perf_counter()
                response = await client.post(
                    "/api/v1/recommendations",
                    json={"budget": None, "recipe_scope": scope, "limit": 100},
                )
                times.append((perf_counter() - start) * 1000)
                assert response.status_code == 200
                sizes.append(len(response.content))
                wire_sizes.append(int(response.headers["content-length"]))
                query_counts.append(len(queries))
            results[scope] = {
                "trials": 5,
                "median_ms": round(median(times), 2),
                "max_ms": round(max(times), 2),
                "response_bytes": max(sizes),
                "wire_bytes_gzip": max(wire_sizes),
                "select_queries": query_counts,
                "total_feasible": response.json()["total_feasible"],
            }
        queries.clear()
        start = perf_counter()
        burst = await asyncio.gather(
            *[
                client.post("/api/v1/recommendations", json={"budget": None, "limit": 100})
                for _ in range(24)
            ]
        )
        results["burst"] = {
            "requests": 24,
            "elapsed_ms": round((perf_counter() - start) * 1000, 2),
            "statuses": dict(Counter(r.status_code for r in burst)),
            "sql_queries": len(queries),
            "busy_have_retry_after": all(
                r.headers.get("retry-after") == "1" for r in burst if r.status_code == 503
            ),
        }
        assert (await client.get("/health")).status_code == 200
        assert (
            await client.post("/api/v1/recommendations", json={"budget": None})
        ).status_code == 200
    return {
        "environment": (
            "Local Windows ASGI/SQLite; pinned catalog with development fallback prices "
            "and household estimates. No network or production traffic. "
            "Not a Railway latency forecast."
        ),
        "results": results,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    with TemporaryDirectory(prefix="cravewise-api-benchmark-") as directory:
        engine = create_engine(
            f"sqlite:///{Path(directory).as_posix()}/catalog.db",
            connect_args={"check_same_thread": False},
            pool_size=4,
            max_overflow=0,
        )
        try:
            Base.metadata.create_all(engine)
            with Session(engine) as db, db.begin():
                seed_catalog(db, load_catalog())
                promote_reviewed_catalog(db, dry_run=False)
                promote_real_catalog(db, dry_run=False)
                promote_discovery_catalog(db, dry_run=False)
                promote_discovery_catalog(db, bundle=PRACTICAL_CATALOG, dry_run=False)
                bundle = json.loads(
                    Path(__file__).with_name("professional_catalog.json").read_text("utf-8")
                )
                additions = promote_discovery_catalog(db, bundle=bundle, dry_run=False)
                promote_quality(db, dry_run=False)
                promote_practical_prices(db, dry_run=False)
                promote_quantity_estimates(db, dry_run=False)
            result = asyncio.run(run(engine))
            result["professional_activation"] = additions
            args.report.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
            print(json.dumps(result, indent=2))
        finally:
            engine.dispose()


if __name__ == "__main__":
    main()
