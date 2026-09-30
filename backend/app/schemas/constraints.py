"""Stateless Phase 1 recommendation constraints."""

from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.ingredients import normalize_name

IngredientName = Annotated[str, Field(min_length=1, max_length=120)]
Restriction = Literal[
    "pork",
    "beef",
    "chicken",
    "seafood",
    "dairy",
    "egg",
    "peanut",
    "soy",
    "gluten",
    "vegetarian",
    "vegan",
]


class MealSearchConstraints(BaseModel):
    model_config = ConfigDict(extra="forbid")

    budget: Decimal = Field(ge=0, max_digits=10, decimal_places=2)
    currency: Literal["TWD"] = "TWD"
    available_ingredients: list[IngredientName] = Field(default_factory=list, max_length=200)
    excluded_ingredients: list[IngredientName] = Field(default_factory=list, max_length=200)
    restrictions: list[Restriction] = Field(default_factory=list, max_length=20)
    limit: int = Field(default=20, ge=1, le=100, strict=True)

    @field_validator("currency", mode="before")
    @classmethod
    def normalize_currency(cls, value: str) -> str:
        return value.strip().upper() if isinstance(value, str) else value

    @field_validator("available_ingredients", "excluded_ingredients", "restrictions", mode="before")
    @classmethod
    def normalize_ingredients(cls, values):
        # Let Pydantic report malformed list/items rather than coercing arbitrary values.
        if not isinstance(values, list) or any(not isinstance(value, str) for value in values):
            return values
        return list(dict.fromkeys(normalize_name(value) for value in values))
