"""Request contract reserved for the first constraint recommendation endpoint."""

from decimal import Decimal

from pydantic import BaseModel, Field, field_validator


class MealSearchConstraints(BaseModel):
    budget: Decimal = Field(gt=0, max_digits=10, decimal_places=2)
    currency: str = Field(default="TWD", pattern=r"^[A-Z]{3}$")
    available_ingredients: list[str] = Field(default_factory=list)
    excluded_ingredients: list[str] = Field(default_factory=list)

    @field_validator("currency", mode="before")
    @classmethod
    def normalize_currency(cls, value: str) -> str:
        return value.strip().upper() if isinstance(value, str) else value

    @field_validator("available_ingredients", "excluded_ingredients")
    @classmethod
    def normalize_ingredients(cls, values: list[str]) -> list[str]:
        names = [" ".join(value.split()).casefold() for value in values]
        if any(not name for name in names):
            raise ValueError("Ingredient names cannot be blank")
        return list(dict.fromkeys(names))
