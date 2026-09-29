"""Recipe catalog queries. Future candidate retrieval can grow here."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Recipe


def list_recipes(session: Session, *, limit: int) -> list[Recipe]:
    statement = select(Recipe).order_by(Recipe.name, Recipe.id).limit(limit)
    return list(session.scalars(statement))
