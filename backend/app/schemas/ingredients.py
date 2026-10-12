"""Minimal canonical pantry vocabulary."""

from pydantic import BaseModel, Field


class IngredientSummary(BaseModel):
    id: int
    name: str
    related_forms: list[str] = Field(default_factory=list)
