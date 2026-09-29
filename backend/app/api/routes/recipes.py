"""Versioned recipe catalog endpoint."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.database import get_session
from app.schemas.recipes import RecipeSummary
from app.services.recipes import list_recipe_summaries

router = APIRouter(prefix="/recipes", tags=["recipes"])


@router.get("", response_model=list[RecipeSummary])
def get_recipes(
    session: Annotated[Session, Depends(get_session)],
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> list[RecipeSummary]:
    try:
        return list_recipe_summaries(session, limit=limit)
    except SQLAlchemyError:
        raise HTTPException(status_code=503, detail="Database unavailable") from None
