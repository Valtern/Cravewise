"""Pinned offline reviews and reversible development-only metadata promotion."""

import argparse
import json
from collections import Counter
from functools import lru_cache
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import engine_for_url
from app.core.recipe_quality import KINDS, POLICY
from app.data.seed_catalog import check_development_target
from app.models import ImportedRecipe


@lru_cache
def reviewed_catalog() -> dict:
    result = {}
    for filename in (
        "recipe_quality_reviews.json",
        "expansion_quality_reviews.json",
        "asian_quality_reviews.json",
        "everyday_quality_reviews.json",
    ):
        path = Path(__file__).with_name(filename)
        if (
            filename in {"asian_quality_reviews.json", "everyday_quality_reviews.json"}
            and not path.exists()
        ):
            continue
        manifest = json.loads(path.read_text("utf-8"))
        if manifest["policy"] != POLICY:
            raise ValueError("Unsupported recipe review policy")
        for row in manifest["decisions"]:
            key = (row["source"], row["external_id"])
            if key in result or row["category"] not in KINDS or not row["reason"]:
                raise ValueError("Invalid or duplicate recipe review")
            result[key] = {"policy": POLICY, **row}
    return result


def review_for(data: dict) -> dict | None:
    review = reviewed_catalog().get((data["source"], data["external_id"]))
    if review and (
        review["content_hash"] != data["content_hash"] or review["name"] != data["name"]
    ):
        raise ValueError("Recipe source differs from pinned quality review")
    return review


def promote_quality(session: Session, *, dry_run: bool = True) -> dict:
    plan, counts = [], Counter()
    for row in session.scalars(select(ImportedRecipe).order_by(ImportedRecipe.id)):
        if not row.recipe_id or not row.recipe.is_active:
            continue
        review = review_for(
            {
                "source": row.source,
                "external_id": row.external_id,
                "content_hash": row.content_hash,
                "name": row.recipe.name,
            }
        )
        if not review:
            raise ValueError("Active imported recipe lacks a pinned quality review")
        counts[review["category"]] += 1
        if row.data.get("quality_review") != review:
            plan.append((row, review))
    if not dry_run:
        for row, review in plan:
            row.data = {**row.data, "quality_review": review}
    return {
        "policy": POLICY,
        "dry_run": dry_run,
        "reviews_updated": len(plan),
        "categories": dict(sorted(counts.items())),
        "meal_suitable": counts["main"] + counts["breakfast"],
        "recipes_deleted": 0,
        "source_instructions_changed": 0,
        "prices_changed": 0,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--expected-host")
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    url = get_settings().sqlalchemy_database_url
    if not url:
        parser.error("Configure the development database")
    check_development_target(url, args.expected_host)
    engine = engine_for_url(url)
    try:
        with Session(engine) as db, db.begin():
            result = promote_quality(db, dry_run=not args.write)
        output = json.dumps(result, indent=2) + "\n"
        if args.report:
            args.report.write_text(output, encoding="utf-8")
        print(output)
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
