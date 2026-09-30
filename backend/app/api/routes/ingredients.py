"""Versioned canonical ingredient catalog endpoint."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.database import get_session
from app.schemas.ingredients import IngredientSummary
from app.services.ingredients import list_ingredient_summaries

router = APIRouter(prefix="/ingredients", tags=["ingredients"])


@router.get("", response_model=list[IngredientSummary])
def get_ingredients(
    session: Annotated[Session, Depends(get_session)], response: Response
) -> list[IngredientSummary]:
    try:
        ingredients = list_ingredient_summaries(session)
    except SQLAlchemyError:
        raise HTTPException(status_code=503, detail="Database unavailable") from None
    response.headers["Cache-Control"] = "public, max-age=300"
    return ingredients
