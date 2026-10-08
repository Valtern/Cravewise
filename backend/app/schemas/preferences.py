"""The three supported account preferences, using catalog/restriction identity."""

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.ingredients import normalize_name
from app.schemas.constraints import IngredientName, Restriction


class CustomerPreferences(BaseModel):
    model_config = ConfigDict(extra="forbid")

    pantry: list[IngredientName] = Field(default_factory=list, max_length=200)
    budget: int | None = Field(default=100, ge=0, le=1000, strict=True)
    restrictions: list[Restriction] = Field(default_factory=list, max_length=20)

    @field_validator("pantry", "restrictions", mode="after")
    @classmethod
    def canonical_values(cls, values: list[str]) -> list[str]:
        return sorted(set(normalize_name(value) for value in values))
