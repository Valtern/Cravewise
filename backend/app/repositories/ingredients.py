"""Canonical ingredient catalog query."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Ingredient


def list_ingredients(session: Session) -> list[Ingredient]:
    statement = select(Ingredient).order_by(Ingredient.normalized_name, Ingredient.id)
    return list(session.scalars(statement))
