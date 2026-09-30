"""Minimal canonical pantry vocabulary."""

from pydantic import BaseModel


class IngredientSummary(BaseModel):
    id: int
    name: str
