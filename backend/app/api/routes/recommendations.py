"""Versioned stateless Phase 1 recommendation endpoint."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.database import get_session
from app.schemas.constraints import MealSearchConstraints
from app.schemas.incomplete_costs import IncompleteCostConstraints, IncompleteCostResponse
from app.schemas.recommendations import RecommendationResponse
from app.services.incomplete_costs import browse_incomplete_costs
from app.services.search import recommend_meals

router = APIRouter(prefix="/recommendations", tags=["recommendations"])


@router.post("", response_model=RecommendationResponse)
def post_recommendations(
    constraints: MealSearchConstraints,
    session: Annotated[Session, Depends(get_session)],
) -> RecommendationResponse:
    try:
        return recommend_meals(session, constraints)
    except SQLAlchemyError:
        raise HTTPException(status_code=503, detail="Database unavailable") from None


@router.post("/incomplete-costs", response_model=IncompleteCostResponse)
def post_incomplete_costs(
    constraints: IncompleteCostConstraints,
    session: Annotated[Session, Depends(get_session)],
) -> IncompleteCostResponse:
    return browse_incomplete_costs(session, constraints)
