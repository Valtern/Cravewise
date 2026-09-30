"""Validate and insert the synthetic catalog without overwriting existing data."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.engine import make_url
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import engine_for_url
from app.models import Ingredient, IngredientPrice, Recipe, RecipeIngredient, RecipeTag

SOURCE = "CraveWise synthetic development fixture v1"
FIXTURE_DIR = Path(__file__).with_name("fixtures")
RESTRICTION_TAGS = {
    "contains-pork",
    "contains-beef",
    "contains-chicken",
    "contains-seafood",
    "contains-dairy",
    "contains-egg",
    "contains-peanut",
    "contains-soy",
    "contains-gluten",
}
TAGS = RESTRICTION_TAGS | {
    "vegetarian",
    "vegan",
    "spicy",
    "quick",
    "rice",
    "noodles",
    "soup",
    "stew",
    "curry",
    "breakfast",
    "sandwich",
    "pasta",
    "stir-fry",
}
ANIMAL_TAGS = {"contains-pork", "contains-beef", "contains-chicken", "contains-seafood"}
Unit = Literal["g", "ml", "piece"]
Quantity = Annotated[Decimal, Field(gt=0, max_digits=12, decimal_places=3)]
Text = Annotated[str, Field(min_length=1)]


class FixtureModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class SeedIngredient(FixtureModel):
    name: Annotated[str, Field(min_length=1, max_length=120)]
    unit: Unit
    tags: list[str]


class SeedPrice(FixtureModel):
    ingredient: Text
    quantity: Quantity
    unit: Unit
    estimated_price: Annotated[Decimal, Field(ge=0, max_digits=12, decimal_places=2)]
    currency: Literal["TWD"]
    source: Literal["CraveWise synthetic development fixture v1"]
    observed_at: datetime


class SeedQuantity(FixtureModel):
    ingredient: Text
    quantity: Quantity
    unit: Unit


class SeedRecipe(FixtureModel):
    name: Annotated[str, Field(min_length=1, max_length=200)]
    description: Text
    prep_minutes: Annotated[int, Field(gt=0)]
    servings: Annotated[int, Field(gt=0)]
    instructions: Text
    cuisine: Annotated[str, Field(min_length=1, max_length=80)]
    source: Literal["CraveWise synthetic development fixture v1"]
    ingredients: Annotated[list[SeedQuantity], Field(min_length=1)]
    tags: Annotated[list[str], Field(min_length=1)]


class Catalog(FixtureModel):
    ingredients: list[SeedIngredient]
    prices: list[SeedPrice]
    recipes: list[SeedRecipe]


def normalize_name(value: str) -> str:
    return " ".join(value.lower().split())


def validate_catalog(catalog: Catalog) -> Catalog:
    """Check cross-file identity, price coverage and declared fixture tags."""
    if len(catalog.recipes) != 100:
        raise ValueError("The development fixture must contain exactly 100 recipes")
    names = [normalize_name(recipe.name) for recipe in catalog.recipes]
    if len(set(names)) != len(names):
        raise ValueError("Recipe names must be unique")
    ingredients = {item.name: item for item in catalog.ingredients}
    if len(ingredients) != len(catalog.ingredients):
        raise ValueError("Ingredient names must be unique")
    for item in catalog.ingredients:
        if item.name != normalize_name(item.name):
            raise ValueError(f"Ingredient must use a normalized name: {item.name}")
        if len(set(item.tags)) != len(item.tags) or not set(item.tags) <= RESTRICTION_TAGS:
            raise ValueError(f"Invalid ingredient tags: {item.name}")
    prices = {item.ingredient: item for item in catalog.prices}
    if len(prices) != len(catalog.prices) or set(prices) != set(ingredients):
        raise ValueError("Every ingredient must have exactly one reference price")
    for price in catalog.prices:
        if price.unit != ingredients[price.ingredient].unit:
            raise ValueError(f"Reference price unit mismatch: {price.ingredient}")
        if price.observed_at.utcoffset() != timedelta(0):
            raise ValueError("Price observation timestamps must use UTC")
    used = set()
    for recipe in catalog.recipes:
        recipe_names = [item.ingredient for item in recipe.ingredients]
        if len(set(recipe_names)) != len(recipe_names):
            raise ValueError(f"Duplicate recipe ingredient: {recipe.name}")
        restrictions = set()
        for item in recipe.ingredients:
            if item.ingredient not in ingredients:
                raise ValueError(f"Unknown ingredient in {recipe.name}: {item.ingredient}")
            if item.unit != ingredients[item.ingredient].unit:
                raise ValueError(f"Recipe unit mismatch: {recipe.name}, {item.ingredient}")
            used.add(item.ingredient)
            restrictions.update(ingredients[item.ingredient].tags)
        tags = set(recipe.tags)
        if len(tags) != len(recipe.tags) or not tags <= TAGS:
            raise ValueError(f"Invalid recipe tags: {recipe.name}")
        if tags & RESTRICTION_TAGS != restrictions:
            raise ValueError(f"Restriction tags disagree with ingredients: {recipe.name}")
        vegetarian = not restrictions & ANIMAL_TAGS
        vegan = vegetarian and not restrictions & {"contains-dairy", "contains-egg"}
        if ("vegetarian" in tags) != vegetarian or ("vegan" in tags) != vegan:
            raise ValueError(f"Diet tags disagree with ingredients: {recipe.name}")
    if used != set(ingredients):
        raise ValueError("Ingredient fixture must contain only ingredients used by recipes")
    return catalog


def load_catalog(directory: Path = FIXTURE_DIR) -> Catalog:
    data = {
        key: json.loads((directory / filename).read_text(encoding="utf-8"))
        for key, filename in (
            ("ingredients", "ingredients.json"),
            ("prices", "ingredient_prices.json"),
            ("recipes", "recipes.json"),
        )
    }
    return validate_catalog(Catalog.model_validate(data))


def seed_catalog(session: Session, catalog: Catalog) -> int:
    """Insert missing fixture records; reject drift and let the caller commit once."""
    validate_catalog(catalog)
    ingredients = {item.normalized_name: item for item in session.scalars(select(Ingredient))}
    for item in catalog.ingredients:
        if item.name not in ingredients:
            ingredient = Ingredient(name=item.name, normalized_name=item.name)
            session.add(ingredient)
            ingredients[item.name] = ingredient
    session.flush()
    prices = {}
    for item in session.scalars(select(IngredientPrice).where(IngredientPrice.source == SOURCE)):
        if item.ingredient_id in prices:
            raise ValueError("Duplicate fixture-owned reference prices in database")
        prices[item.ingredient_id] = item
    for item in catalog.prices:
        ingredient_id = ingredients[item.ingredient].id
        existing = prices.get(ingredient_id)
        fields = item.model_dump(exclude={"ingredient", "observed_at"})
        if existing:
            if any(getattr(existing, key) != value for key, value in fields.items()):
                raise ValueError(f"Existing fixture price differs: {item.ingredient}")
            # SQLite drops timezone metadata; compare the stored UTC wall time.
            if existing.observed_at.replace(tzinfo=None) != item.observed_at.replace(tzinfo=None):
                raise ValueError(f"Existing price observation differs: {item.ingredient}")
        else:
            session.add(
                IngredientPrice(
                    ingredient_id=ingredient_id, **item.model_dump(exclude={"ingredient"})
                )
            )
    recipes = {}
    for item in session.scalars(select(Recipe).where(Recipe.source == SOURCE)):
        key = normalize_name(item.name)
        if key in recipes:
            raise ValueError("Duplicate fixture-owned recipes in database")
        recipes[key] = item
    fixture_names = {normalize_name(item.name) for item in catalog.recipes}
    if set(recipes) - fixture_names:
        raise ValueError("Database contains fixture recipes absent from these files")
    added = 0
    for item in catalog.recipes:
        fields = item.model_dump(exclude={"ingredients", "tags"})
        quantities = {
            ingredients[q.ingredient].id: (q.quantity, q.unit, False) for q in item.ingredients
        }
        existing = recipes.get(normalize_name(item.name))
        if existing:
            actual = {
                q.ingredient_id: (q.quantity, q.unit, q.is_optional) for q in existing.ingredients
            }
            if (
                any(getattr(existing, key) != value for key, value in fields.items())
                or actual != quantities
                or {tag.name for tag in existing.tags} != set(item.tags)
            ):
                raise ValueError(f"Existing fixture recipe differs: {item.name}")
        else:
            recipe = Recipe(**fields)
            recipe.ingredients = [
                RecipeIngredient(
                    ingredient_id=ingredient_id, quantity=quantity, unit=unit, is_optional=optional
                )
                for ingredient_id, (quantity, unit, optional) in quantities.items()
            ]
            recipe.tags = [RecipeTag(name=tag) for tag in item.tags]
            session.add(recipe)
            added += 1
    session.flush()
    return added


def check_development_target(url: str, expected_host: str | None) -> None:
    target = make_url(url)
    if target.get_backend_name() == "sqlite":
        return
    if (
        target.get_backend_name() != "postgresql"
        or not expected_host
        or target.host != expected_host
    ):
        raise ValueError(
            "PostgreSQL seeding requires --expected-host matching the development host"
        )
    if target.query.get("sslmode") not in {"require", "verify-ca", "verify-full"}:
        raise ValueError("PostgreSQL development seeding requires TLS")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--validate-only", action="store_true", help="Check fixtures without a DB")
    parser.add_argument(
        "--expected-host", help="Verified development DB host; required for Postgres"
    )
    args = parser.parse_args()
    try:
        catalog = load_catalog()
        if args.validate_only:
            print(f"Validated 100 recipes, {len(catalog.ingredients)} ingredients and prices")
            return
        url = get_settings().sqlalchemy_database_url
        if not url:
            raise ValueError("Configure the development database before seeding")
        check_development_target(url, args.expected_host)
        with Session(engine_for_url(url)) as session, session.begin():
            added = seed_catalog(session, catalog)
        print(f"Seed complete: {added} recipes added; fixture catalog contains 100 recipes")
    except (OSError, ValueError) as error:
        parser.exit(1, f"Seed failed: {error}\n")
    except SQLAlchemyError:
        parser.exit(1, "Seed failed: database operation failed; transaction rolled back\n")


if __name__ == "__main__":
    main()
