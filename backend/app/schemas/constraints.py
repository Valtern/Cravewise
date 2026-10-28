"""Stateless Phase 1 recommendation constraints."""

from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationInfo, field_validator

from app.core.ingredients import normalize_name

IngredientName = Annotated[str, Field(min_length=1, max_length=120)]
INGREDIENT_ENTRY_LIMIT = 200
RESTRICTION_ENTRY_LIMIT = 20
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

    # Explicit null means No limit; omission remains invalid. Zero retains the
    # existing zero additional spend semantics.
    budget: Decimal | None = Field(ge=0, max_digits=10, decimal_places=2)
    currency: Literal["TWD"] = "TWD"
    # Presence only: every required canonical identity, including water/seasonings.
    cook_now: bool = Field(default=False, strict=True)
    craving: str = Field(default="", max_length=300, strict=True)
    search_mode: Literal["ordinary", "experimental"] = "ordinary"
    recipe_scope: Literal[
        "meals", "all", "main", "breakfast", "side", "snack", "dessert", "beverage", "component"
    ] = "meals"
    available_ingredients: list[IngredientName] = Field(
        default_factory=list, max_length=INGREDIENT_ENTRY_LIMIT
    )
    excluded_ingredients: list[IngredientName] = Field(
        default_factory=list, max_length=INGREDIENT_ENTRY_LIMIT
    )
    restrictions: list[Restriction] = Field(
        default_factory=list, max_length=RESTRICTION_ENTRY_LIMIT
    )
    limit: int = Field(default=20, ge=1, le=100, strict=True)
    offset: int = Field(default=0, ge=0, le=100000, strict=True)

    @field_validator("currency", mode="before")
    @classmethod
    def normalize_currency(cls, value: str) -> str:
        return value.strip().upper() if isinstance(value, str) else value

    @field_validator("craving")
    @classmethod
    def normalize_craving(cls, value: str) -> str:
        if any(ord(char) < 32 and char not in "\t\n\r" for char in value):
            raise ValueError("Craving contains unsupported control characters")
        return " ".join(value.split())

    @field_validator("available_ingredients", "excluded_ingredients", "restrictions", mode="before")
    @classmethod
    def normalize_ingredients(cls, values, info: ValidationInfo):
        # Check the submitted array before deduplication can hide an oversized input.
        maximum = (
            RESTRICTION_ENTRY_LIMIT if info.field_name == "restrictions" else INGREDIENT_ENTRY_LIMIT
        )
        if isinstance(values, list) and len(values) > maximum:
            raise ValueError(f"At most {maximum} entries are allowed")
        # Let Pydantic report malformed list/items rather than coercing arbitrary values.
        if not isinstance(values, list) or any(not isinstance(value, str) for value in values):
            return values
        return list(dict.fromkeys(normalize_name(value) for value in values))
