"""Freeze public catalog/evidence only; never export customers or credentials."""

import argparse
import gzip
import hashlib
import json
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

from sqlalchemy import Date, DateTime, Numeric, func, inspect, select, text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import engine_for_url
from app.data.seed_catalog import check_development_target
from app.models import (
    DailyPriceReference,
    ImportedRecipe,
    Ingredient,
    IngredientPrice,
    PriceObservation,
    Recipe,
    RecipeIngredient,
    RecipeTag,
)
from app.repositories.recipes import list_recipe_candidates

ROOT = Path(__file__).parent


def encoded(value):
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return str(value)
    raise TypeError(type(value).__name__)


def columns(row):
    return {c.key: getattr(row, c.key) for c in inspect(type(row)).columns} if row else None


def export(expected_host: str, destination: Path, *, all_ingredients: bool = False):
    url = get_settings().sqlalchemy_database_url
    check_development_target(url, expected_host)
    engine = engine_for_url(url)
    try:
        with Session(engine) as session, session.begin():
            session.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY"))
            recipes = list_recipe_candidates(session)
            ingredients = {
                line.ingredient.id: line.ingredient for r in recipes for line in r.ingredients
            }
            if all_ingredients:
                ingredients.update({i.id: i for i in session.scalars(select(Ingredient))})
            data = {
                "version": "phase1-snapshot-v1",
                "captured_at": datetime.now(UTC).isoformat(),
                "environment": "development-read-only",
                "implementation_start": "25d761c5137fed02c45e995fb6e433a03d368595",
                "canonical_count": session.scalar(select(func.count()).select_from(Ingredient)),
                "inactive_count": session.scalar(
                    select(func.count()).select_from(Recipe).where(Recipe.is_active.is_(False))
                ),
                "ingredients": [
                    {
                        "ingredient": columns(i),
                        "prices": [
                            {
                                "price": columns(p),
                                "daily": columns(p.daily_reference),
                                "observation": columns(p.observation),
                            }
                            for p in sorted(i.prices, key=lambda p: p.id)
                        ],
                    }
                    for i in sorted(ingredients.values(), key=lambda i: i.id)
                ],
                "recipes": [
                    {
                        "recipe": columns(r),
                        "import": columns(r.import_record),
                        "tags": [columns(t) for t in sorted(r.tags, key=lambda t: t.name)],
                        "lines": [
                            columns(line)
                            for line in sorted(r.ingredients, key=lambda line: line.ingredient_id)
                        ],
                    }
                    for r in sorted(recipes, key=lambda r: r.id)
                ],
            }
        raw = json.dumps(
            data, default=encoded, sort_keys=True, separators=(",", ":"), ensure_ascii=False
        ).encode()
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(gzip.compress(raw, mtime=0))
        print(
            json.dumps(
                {
                    "active": len(recipes),
                    "canonical": data["canonical_count"],
                    "inactive": data["inactive_count"],
                    "snapshot_sha256": hashlib.sha256(raw).hexdigest(),
                    "bytes": len(raw),
                    "compressed_bytes": destination.stat().st_size,
                }
            )
        )
    finally:
        engine.dispose()


def load(path: Path = ROOT / "catalog.json.gz"):
    raw = gzip.decompress(path.read_bytes())
    data = json.loads(raw)
    assert data["version"] == "phase1-snapshot-v1"
    return data, hashlib.sha256(raw).hexdigest()


def model(cls, values):
    result = {}
    for c in inspect(cls).columns:
        value = values.get(c.key)
        if value is not None:
            if isinstance(c.type, DateTime):
                value = datetime.fromisoformat(value)
            elif isinstance(c.type, Date):
                value = date.fromisoformat(value)
            elif isinstance(c.type, Numeric):
                value = Decimal(value)
        result[c.key] = value
    return cls(**result)


def candidates(data):
    """Hydrate transient ORM records for production evaluation; no DB or HTTP."""
    ingredients = {}
    for row in data["ingredients"]:
        ingredient = model(Ingredient, row["ingredient"])
        ingredients[ingredient.id] = ingredient
        for entry in row["prices"]:
            price = model(IngredientPrice, entry["price"])
            if entry["daily"]:
                price.daily_reference = model(DailyPriceReference, entry["daily"])
            if entry["observation"]:
                price.observation = model(PriceObservation, entry["observation"])
            ingredient.prices.append(price)
    recipes = []
    for row in data["recipes"]:
        recipe = model(Recipe, row["recipe"])
        if row["import"]:
            recipe.import_record = model(ImportedRecipe, row["import"])
        recipe.tags = [model(RecipeTag, t) for t in row["tags"]]
        for entry in row["lines"]:
            line = model(RecipeIngredient, entry)
            line.ingredient = ingredients[line.ingredient_id]
            recipe.ingredients.append(line)
        recipes.append(recipe)
    return recipes


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expected-host", required=True)
    parser.add_argument("--output", type=Path, default=ROOT / "catalog.json.gz")
    parser.add_argument("--all-ingredients", action="store_true")
    args = parser.parse_args()
    export(args.expected_host, args.output, all_ingredients=args.all_ingredients)
